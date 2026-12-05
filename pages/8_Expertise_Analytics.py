"""
Expertise Analytics page for EduPro Analytics.

Compares instructor counts, average ratings, experience, and transaction
volume across subject-matter expertise domains, with leaderboards, box plots,
domain-by-gender heatmaps, and CSV export.
"""

import pandas as pd
import streamlit as st

from analysis import analyze_expertise_performance, evaluate_instructor_performance
from kpi_calculations import format_kpi_value
from ui_helpers import (
    get_active_sheets,
    inject_custom_css,
    is_synthetic_mode,
    render_kpi_grid,
    render_page_header,
    render_sidebar_controls,
    render_synthetic_banner,
)
from utils import dataframe_to_csv_bytes
from visualizations import (
    plot_box,
    plot_distribution_bar,
    plot_heatmap,
    plot_pie_or_donut,
    plot_ranking_horizontal_bar,
)


def render_page() -> None:
    """Render the Expertise Analytics page."""
    render_page_header(
        "Expertise Analytics",
        "Domain-level instructor composition, rating benchmarks, and transaction volume by expertise.",
    )
    render_synthetic_banner("Expertise Analytics")

    sheets = get_active_sheets()
    teachers_df = sheets.get("Teachers", pd.DataFrame()).copy()
    courses_df = sheets.get("Courses", pd.DataFrame())
    tx_df = sheets.get("Transactions", pd.DataFrame())

    if teachers_df.empty:
        st.info(
            "No instructor records are loaded under the current dataset source. "
            "Select 'Synthetic Instructor and Course Dataset' or 'Combined Demo View' in the sidebar."
        )
        return

    perf_df = evaluate_instructor_performance(teachers_df, courses_df, tx_df)

    with st.expander("Interactive Expertise Filters", expanded=True):
        f1, f2, f3 = st.columns([2, 1.5, 2])
        domains = sorted(perf_df["Expertise"].dropna().astype(str).unique().tolist())
        sel_domains = f1.multiselect("Expertise Domains", options=domains, default=domains)

        genders = sorted(perf_df["Gender"].dropna().astype(str).unique().tolist())
        sel_genders = f2.multiselect("Gender", options=genders, default=genders)

        valid_rat = perf_df["TeacherRating"].dropna()
        if not valid_rat.empty and valid_rat.min() < valid_rat.max():
            rat_range = f3.slider(
                "Teacher Rating",
                min_value=float(round(valid_rat.min(), 2)),
                max_value=float(round(valid_rat.max(), 2)),
                value=(float(round(valid_rat.min(), 2)), float(round(valid_rat.max(), 2))),
                step=0.05,
            )
        else:
            rat_range = None
            f3.caption("Rating range unavailable.")

    filtered = perf_df.copy()
    if sel_domains:
        filtered = filtered[filtered["Expertise"].astype(str).isin(sel_domains)]
    if sel_genders:
        filtered = filtered[filtered["Gender"].astype(str).isin(sel_genders)]
    if rat_range is not None:
        filtered = filtered[
            filtered["TeacherRating"].isna()
            | ((filtered["TeacherRating"] >= rat_range[0]) & (filtered["TeacherRating"] <= rat_range[1]))
        ]

    exp_summary = analyze_expertise_performance(filtered, tx_df)
    if exp_summary.empty:
        st.warning("No expertise data matches the selected filters.")
        return

    top_rated_row = exp_summary.sort_values("AvgTeacherRating", ascending=False).iloc[0]
    largest_row = exp_summary.sort_values("InstructorCount", ascending=False).iloc[0]
    top_tx_row = exp_summary.sort_values("TotalTransactions", ascending=False).iloc[0]
    tag = " [Synthetic]" if is_synthetic_mode() else ""
    render_kpi_grid(
        [
            {"label": "Expertise Domains" + tag, "value": format_kpi_value(len(exp_summary), "int"), "subtitle": "Active domains in slice", "accent": "navy"},
            {
                "label": "Highest-Rated Domain" + tag,
                "value": str(top_rated_row["Expertise"]),
                "subtitle": f"Avg Rating: {top_rated_row['AvgTeacherRating']:.2f}" if pd.notna(top_rated_row["AvgTeacherRating"]) else "N/A",
                "accent": "teal",
            },
            {"label": "Largest Domain" + tag, "value": str(largest_row["Expertise"]), "subtitle": f"{int(largest_row['InstructorCount'])} instructors", "accent": "navy"},
            {"label": "Top Transaction Domain" + tag, "value": str(top_tx_row["Expertise"]), "subtitle": f"{int(top_tx_row['TotalTransactions']):,} transactions", "accent": "teal"},
        ]
    )

    st.markdown("---")
    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        st.plotly_chart(
            plot_ranking_horizontal_bar(
                exp_summary,
                "Expertise",
                "AvgTeacherRating",
                "Expertise Leaderboard by Average Teacher Rating",
                top_n=len(exp_summary),
                x_label="Average Teacher Rating",
            ),
            use_container_width=True,
        )
    with r1_c2:
        st.plotly_chart(
            plot_distribution_bar(
                exp_summary,
                "Expertise",
                "TotalTransactions",
                "Transaction Volume by Expertise Domain",
                x_label="Expertise Domain",
                y_label="Total Transactions",
            ),
            use_container_width=True,
        )

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        st.plotly_chart(
            plot_box(
                filtered,
                "Expertise",
                "TeacherRating",
                "Teacher Rating Distribution by Expertise",
                x_label="Expertise Domain",
                y_label="Teacher Rating",
            ),
            use_container_width=True,
        )
    with r2_c2:
        st.plotly_chart(
            plot_pie_or_donut(
                exp_summary,
                "Expertise",
                "InstructorCount",
                "Instructor Share by Expertise",
                hole=0.45,
            ),
            use_container_width=True,
        )

    st.plotly_chart(
        plot_heatmap(
            filtered,
            "Gender",
            "Expertise",
            "TeacherRating",
            "Heatmap: Mean Teacher Rating (Expertise vs Gender)",
            aggfunc="mean",
            z_label="Mean Rating",
        ),
        use_container_width=True,
    )

    st.subheader("Expertise Performance Leaderboard")
    st.dataframe(exp_summary, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Expertise Summary (CSV)",
        data=dataframe_to_csv_bytes(exp_summary),
        file_name="edupro_expertise_analytics.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Expertise Analytics | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()

