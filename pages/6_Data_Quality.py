"""
Data Quality Report page for EduPro Analytics.

Presents configurable validation rules, missing-value profiles, duplicate
and foreign-key diagnostics, original-vs-cleaned comparison previews,
and non-destructive cleaning review workflows with export support.
"""

import pandas as pd
import streamlit as st

from config import SHEET_NAMES, ValidationConfig
from data_cleaning import clean_workbook_with_review
from data_loader import load_original_workbook
from data_validation import get_validation_rules_documentation, validate_workbook
from ui_helpers import (
    get_active_sheets,
    get_validation_config,
    inject_custom_css,
    render_kpi_grid,
    render_page_header,
    render_sidebar_controls,
    render_synthetic_banner,
    sanitize_sheets_for_public_export,
    set_active_sheets,
)
from utils import dataframe_to_csv_bytes, mask_users_dataframe, workbooks_to_excel_bytes
from visualizations import plot_distribution_bar


def render_page() -> None:
    """Render the Data Quality Report page."""
    render_page_header(
        "Data Quality Report",
        "Configurable validation diagnostics, original-vs-cleaned comparison, and non-destructive cleaning review.",
    )
    render_synthetic_banner("Data Quality Report")
    sheets = get_active_sheets()
    cfg = get_validation_config()

    with st.expander("Configurable Validation Settings (Rating Scale & Bounds)", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        new_r_min = c1.number_input("Rating Scale Min", min_value=0.0, max_value=10.0, value=float(cfg.rating_min), step=0.5)
        new_r_max = c2.number_input("Rating Scale Max", min_value=1.0, max_value=100.0, value=float(cfg.rating_max), step=0.5)
        new_a_min = c3.number_input("Valid Age Min", min_value=1, max_value=120, value=int(cfg.age_min), step=1)
        new_a_max = c4.number_input("Valid Age Max", min_value=10, max_value=120, value=int(cfg.age_max), step=1)
        if st.button("Apply Validation Configuration"):
            if new_r_min >= new_r_max or new_a_min >= new_a_max:
                st.error("Minimum bounds must be strictly less than maximum bounds.")
            else:
                st.session_state["validation_config"] = ValidationConfig(
                    rating_min=float(new_r_min),
                    rating_max=float(new_r_max),
                    age_min=int(new_a_min),
                    age_max=int(new_a_max),
                    experience_min=cfg.experience_min,
                    experience_max=cfg.experience_max,
                )
                st.success("Validation configuration updated.")
                st.rerun()

    report = validate_workbook(sheets, config=cfg)

    total_missing = sum(r["total_missing_cells"] for r in report["sheet_reports"].values())
    render_kpi_grid(
        [
            {"label": "Validation Errors", "value": f"{report['total_errors']:,}", "subtitle": "Range, email, ID, or FK errors", "accent": "navy"},
            {"label": "Validation Warnings", "value": f"{report['total_warnings']:,}", "subtitle": "Missing optional fields or consistency", "accent": "teal"},
            {"label": "Duplicate Rows", "value": f"{report['total_duplicate_rows']:,}", "subtitle": "Exact full-row duplicates", "accent": "navy"},
            {"label": "Missing Cells", "value": f"{total_missing:,}", "subtitle": "Includes optional Teachers.UserID", "accent": "teal"},
        ]
    )

    st.markdown("---")
    tab_issues, tab_missing, tab_clean, tab_rules = st.tabs(
        [
            "Detected Issues",
            "Missing & Schema Profile",
            "Cleaning Review (Original vs Cleaned)",
            "Validation Rules Guide",
        ]
    )

    with tab_issues:
        issues_df = report["issues_df"]
        if issues_df.empty:
            st.success("Zero validation errors or warnings detected under the current configuration.")
        else:
            f1, f2 = st.columns(2)
            sheet_f = f1.multiselect("Filter by Sheet", options=list(SHEET_NAMES), default=list(SHEET_NAMES))
            sev_f = f2.multiselect("Filter by Severity", options=["Error", "Warning"], default=["Error", "Warning"])
            filtered_issues = issues_df[
                issues_df["Sheet"].isin(sheet_f) & issues_df["Severity"].isin(sev_f)
            ]
            st.dataframe(filtered_issues, use_container_width=True, hide_index=True)
            st.download_button(
                "Download Validation Issues Report (CSV)",
                data=dataframe_to_csv_bytes(filtered_issues),
                file_name="edupro_validation_issues.csv",
                mime="text/csv",
            )

    with tab_missing:
        sheet_choice = st.selectbox("Inspect Sheet Profile", options=list(SHEET_NAMES))
        sr = report["sheet_reports"][sheet_choice]
        p1, p2, p3 = st.columns(3)
        p1.metric("Rows", f"{sr['row_count']:,}")
        p2.metric("Duplicate Rows", f"{sr['duplicate_rows']:,}")
        p3.metric("Duplicate Primary IDs", f"{sr['duplicate_ids']:,}")

        if not sr["schema_valid"]:
            st.error(f"Missing required columns: {sr['missing_columns']}")
        if sr["dtype_issues"]:
            st.warning(f"Data type anomalies: {sr['dtype_issues']}")

        miss_df = sr["missing_summary"]
        c_tbl, c_viz = st.columns([1.2, 1])
        c_tbl.dataframe(miss_df, use_container_width=True, hide_index=True)
        with c_viz:
            st.plotly_chart(
                plot_distribution_bar(
                    miss_df,
                    "Column",
                    "MissingPct",
                    f"Missing Value % — {sheet_choice}",
                    x_label="Column",
                    y_label="Missing %",
                ),
                use_container_width=True,
            )

    with tab_clean:
        st.markdown(
            "Preview non-destructive cleaning transformations before applying them to the working dataset. "
            "**Original files in `data/original/` are never modified.**"
        )
        o1, o2, o3 = st.columns(3)
        drop_dups = o1.checkbox("Remove exact duplicate rows", value=False)
        drop_dup_ids = o2.checkbox("Keep first row per duplicate primary ID", value=False)
        quarantine_fks = o3.checkbox("Quarantine transactions with invalid foreign keys", value=False)

        cleaned_sheets, change_log, quarantined = clean_workbook_with_review(
            sheets,
            config=cfg,
            drop_exact_duplicates=drop_dups,
            drop_duplicate_ids=drop_dup_ids,
            quarantine_invalid_fks=quarantine_fks,
        )

        if "orig_counts_cache" not in st.session_state:
            orig_sheets, orig_path = load_original_workbook()
            st.session_state["orig_counts_cache"] = {s: len(orig_sheets.get(s, pd.DataFrame())) for s in SHEET_NAMES}
            st.session_state["orig_path_cache"] = str(orig_path) if orig_path else None
        orig_counts = st.session_state["orig_counts_cache"]
        orig_path = st.session_state["orig_path_cache"]
        comp_rows = []
        for s in SHEET_NAMES:
            comp_rows.append(
                {
                    "Sheet": s,
                    "OriginalSourceRows": orig_counts.get(s, 0),
                    "CurrentActiveRows": len(sheets.get(s, pd.DataFrame())),
                    "CleanedPreviewRows": len(cleaned_sheets.get(s, pd.DataFrame())),
                }
            )
        st.subheader("Original vs Active vs Cleaned Row Comparison")
        st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)
        if orig_path:
            st.caption(f"Original untouched source: `{orig_path}`")

        st.subheader("Cleaning Action Log")
        st.dataframe(pd.DataFrame(change_log), use_container_width=True, hide_index=True)

        if "Transactions" in quarantined and not quarantined["Transactions"].empty:
            st.warning(f"{len(quarantined['Transactions'])} transaction row(s) would be quarantined due to invalid foreign keys:")
            st.dataframe(quarantined["Transactions"], use_container_width=True, hide_index=True)

        a_col1, a_col2, a_col3 = st.columns(3)
        if a_col1.button("Apply Reviewed Cleaning to Active Dataset", type="primary"):
            set_active_sheets(cleaned_sheets, persist_real=True)
            st.success("Cleaned dataset applied and saved to EduPro_Complete_Dataset.xlsx.")
            st.rerun()

        a_col2.download_button(
            "Download Cleaned Masked Users (CSV)",
            data=dataframe_to_csv_bytes(mask_users_dataframe(cleaned_sheets["Users"])),
            file_name="edupro_cleaned_users_masked.csv",
            mime="text/csv",
        )
        a_col3.download_button(
            "Download Cleaned Workbook (Excel)",
            data=lambda: workbooks_to_excel_bytes(sanitize_sheets_for_public_export(cleaned_sheets)),
            file_name="EduPro_Cleaned_Dataset.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    with tab_rules:
        rules_df = pd.DataFrame(get_validation_rules_documentation(cfg))
        st.dataframe(rules_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    st.set_page_config(page_title="Data Quality Report | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()
