"""
Research Reports page for EduPro Analytics.

Synthesizes dynamic KPI calculations, statistical association tests
(Pearson r & Spearman rho), category/level/expertise comparisons,
data provenance separation, and downloadable Markdown/CSV/Excel reports.
"""

import pandas as pd
import streamlit as st

from analysis import (
    analyze_course_groupings,
    analyze_expertise_performance,
    generate_summary_report_markdown,
    run_combined_analytics,
)
from data_validation import validate_workbook
from kpi_calculations import (
    calculate_course_kpis,
    calculate_documented_kpis,
    calculate_instructor_kpis,
    calculate_transaction_kpis,
    calculate_user_kpis,
    format_kpi_value,
)
from ui_helpers import (
    get_active_sheets,
    get_validation_config,
    inject_custom_css,
    is_synthetic_mode,
    render_kpi_grid,
    render_page_header,
    render_sidebar_controls,
    render_synthetic_banner,
    sanitize_sheets_for_public_export,
)
from utils import dataframe_to_csv_bytes, workbooks_to_excel_bytes


def render_page() -> None:
    """Render the Research Reports page."""
    render_page_header(
        "Research Reports",
        "Dynamic analytical findings, KPI methodology, statistical associations, and exportable research summaries.",
    )
    render_synthetic_banner("Research Reports (Instructor, Course & Transaction sections use Synthetic Demo CSVs)")

    sheets = get_active_sheets()
    cfg = get_validation_config()
    confirmed_enrollments = bool(st.session_state.get("transactions_are_enrollments", False))

    users_df = sheets.get("Users", pd.DataFrame())
    teachers_df = sheets.get("Teachers", pd.DataFrame())
    courses_df = sheets.get("Courses", pd.DataFrame())
    tx_df = sheets.get("Transactions", pd.DataFrame())

    u_kpis = calculate_user_kpis(users_df)
    t_kpis = calculate_instructor_kpis(teachers_df, courses_df, tx_df)
    c_kpis = calculate_course_kpis(courses_df, tx_df)
    tx_kpis = calculate_transaction_kpis(tx_df)
    doc_kpis = calculate_documented_kpis(
        teachers_df,
        courses_df,
        tx_df,
        config=cfg,
        transactions_represent_enrollments=confirmed_enrollments,
    )
    qual = validate_workbook(sheets, config=cfg)

    st.subheader("1. Data Provenance & Separation Summary")
    meta = st.session_state.get("dataset_meta", {})
    syn_tag = " [Synthetic]" if is_synthetic_mode() else ""
    render_kpi_grid(
        [
            {"label": "Original Real Users", "value": format_kpi_value(u_kpis["total_users"], "int"), "subtitle": meta.get("users_origin", "Users table"), "accent": "navy"},
            {"label": "Instructors" + syn_tag, "value": format_kpi_value(t_kpis["total_instructors"], "int"), "subtitle": f"Avg Rating: {format_kpi_value(t_kpis['avg_rating'])}", "accent": "teal"},
            {"label": "Courses" + syn_tag, "value": format_kpi_value(c_kpis["total_courses"], "int"), "subtitle": f"Avg Rating: {format_kpi_value(c_kpis['avg_rating'])}", "accent": "navy"},
            {"label": "Transactions" + syn_tag, "value": format_kpi_value(tx_kpis["total_transactions"], "int"), "subtitle": f"Errors: {qual['total_errors']} | Warnings: {qual['total_warnings']}", "accent": "teal"},
        ]
    )

    st.markdown("---")
    st.subheader("2. Documented KPI Formulas & Live Results")
    kpi_table = pd.DataFrame(
        [
            {
                "KPI": k["name"],
                "Status": k["status"],
                "CalculatedValue": k["formatted_value"],
                "Formula": k["formula"],
                "RequiredColumns": k["required_columns"],
            }
            for k in doc_kpis
        ]
    )
    st.dataframe(kpi_table, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("3. Cross-Entity Statistical Findings (Descriptive & Non-Causal)")
    combined = run_combined_analytics(teachers_df, courses_df, tx_df)
    findings_rows = []
    for key, item in combined.items():
        if item["status"] == "Available":
            findings_rows.append(
                {
                    "Analysis": item["title"],
                    "Status": "Available",
                    "Pearson_r": item.get("pearson_r", ""),
                    "Spearman_rho": item.get("spearman_rho", ""),
                    "Finding": item["summary"],
                    "MethodologicalCaveat": item["caveat"],
                }
            )
        else:
            findings_rows.append(
                {
                    "Analysis": item["title"],
                    "Status": "Insufficient Data",
                    "Pearson_r": "",
                    "Spearman_rho": "",
                    "Finding": item.get("message", "Insufficient data"),
                    "MethodologicalCaveat": "Add required records or switch dataset source.",
                }
            )
    findings_df = pd.DataFrame(findings_rows)
    st.dataframe(findings_df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("4. Category, Level & Expertise Research Tables")
    t1, t2, t3 = st.tabs(["Course Categories", "Course Levels", "Instructor Expertise"])
    with t1:
        cat_df = analyze_course_groupings(courses_df, "CourseCategory", tx_df)
        st.dataframe(cat_df, use_container_width=True, hide_index=True)
    with t2:
        lvl_df = analyze_course_groupings(courses_df, "CourseLevel", tx_df)
        st.dataframe(lvl_df, use_container_width=True, hide_index=True)
    with t3:
        exp_df = analyze_expertise_performance(teachers_df, tx_df)
        st.dataframe(exp_df, use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("5. Export Research Deliverables")
    report_md = generate_summary_report_markdown(
        sheets, u_kpis, t_kpis, c_kpis, tx_kpis, doc_kpis, qual
    )
    if is_synthetic_mode():
        report_md = (
            "> **NOTICE — SYNTHETIC DEMO DATA**: Instructor, Course, and Transaction statistics in this report "
            "are computed from `data/synthetic/` demonstration CSVs and do NOT reflect actual EduPro performance.\n\n"
            + report_md
        )

    e1, e2, e3 = st.columns(3)
    e1.download_button(
        "Download Full Research Report (.md)",
        data=report_md.encode("utf-8"),
        file_name="EduPro_Research_Report.md",
        mime="text/markdown",
        use_container_width=True,
    )
    e2.download_button(
        "Download Statistical Findings (.csv)",
        data=dataframe_to_csv_bytes(findings_df),
        file_name="EduPro_Statistical_Findings.csv",
        mime="text/csv",
        use_container_width=True,
    )
    e3.download_button(
        "Download Active Workbook (.xlsx)",
        data=lambda: workbooks_to_excel_bytes(sanitize_sheets_for_public_export(sheets)),
        file_name="EduPro_Research_Dataset.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Research Reports | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()

