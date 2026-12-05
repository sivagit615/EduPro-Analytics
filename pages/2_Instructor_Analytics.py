"""
Instructor Analytics page for EduPro Analytics.

Evaluates instructor demographics, expertise breakdown, experience-rating
relationships (non-causal), rating distributions, and comparative rankings
using only validated real or explicitly uploaded instructor records.
"""

import pandas as pd
import streamlit as st

from analysis import analyze_expertise_performance, evaluate_instructor_performance
from kpi_calculations import calculate_instructor_kpis, format_kpi_value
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
    plot_correlation_scatter,
    plot_distribution_bar,
    plot_histogram,
    plot_pie_or_donut,
    plot_ranking_horizontal_bar,
)


def render_page() -> None:
    """Render the Instructor Analytics page."""
    render_page_header(
        "Instructor Analytics",
        "Instructor ratings, experience profiles, expertise comparisons, and performance leaderboards.",
    )
    render_synthetic_banner("Instructor Analytics")
    sheets = get_active_sheets()
    teachers_df = sheets.get("Teachers", pd.DataFrame()).copy()
    courses_df = sheets.get("Courses", pd.DataFrame())
    tx_df = sheets.get("Transactions", pd.DataFrame())

    if teachers_df.empty:
        st.info(
            "No instructor records are loaded under 'Original Users Dataset' mode (Users are never "
            "converted into instructors automatically). Switch to 'Synthetic Instructor and Course Dataset' "
            "or 'Combined Demo View' in the sidebar."
        )
        return

    perf_df = evaluate_instructor_performance(teachers_df, courses_df, tx_df)

    with st.expander("Interactive Instructor Filters", expanded=True):
        f1, f2, f3, f4 = st.columns([2, 1.5, 2, 2])
        exp_domains = sorted(perf_df["Expertise"].dropna().astype(str).unique().tolist())
        sel_domains = f1.multiselect("Expertise", options=exp_domains, default=exp_domains)

        genders = sorted(perf_df["Gender"].dropna().astype(str).unique().tolist())
        sel_genders = f2.multiselect("Gender", options=genders, default=genders)

        valid_exp = perf_df["YearsOfExperience"].dropna()
        if not valid_exp.empty and valid_exp.min() < valid_exp.max():
            exp_range = f3.slider(
                "Years of Experience",
                min_value=int(valid_exp.min()),
                max_value=int(valid_exp.max()),
                value=(int(valid_exp.min()), int(valid_exp.max())),
            )
        else:
            exp_range = None
            f3.caption("Experience range filter unavailable.")

        valid_rat = perf_df["TeacherRating"].dropna()
        if not valid_rat.empty and valid_rat.min() < valid_rat.max():
            rat_range = f4.slider(
                "Teacher Rating",
                min_value=float(round(valid_rat.min(), 2)),
                max_value=float(round(valid_rat.max(), 2)),
                value=(float(round(valid_rat.min(), 2)), float(round(valid_rat.max(), 2))),
                step=0.05,
            )
        else:
            rat_range = None
            f4.caption("Rating range filter unavailable.")

    filtered = perf_df.copy()
    if sel_domains:
        filtered = filtered[filtered["Expertise"].astype(str).isin(sel_domains)]
    if sel_genders:
        filtered = filtered[filtered["Gender"].astype(str).isin(sel_genders)]
    if exp_range is not None:
        filtered = filtered[
            filtered["YearsOfExperience"].isna()
            | ((filtered["YearsOfExperience"] >= exp_range[0]) & (filtered["YearsOfExperience"] <= exp_range[1]))
        ]
    if rat_range is not None:
        filtered = filtered[
            filtered["TeacherRating"].isna()
            | ((filtered["TeacherRating"] >= rat_range[0]) & (filtered["TeacherRating"] <= rat_range[1]))
        ]

    kpis = calculate_instructor_kpis(filtered, courses_df, tx_df)
    syn_tag = " [Synthetic]" if is_synthetic_mode() else ""
    render_kpi_grid(
        [
            {"label": "Total Instructors" + syn_tag, "value": format_kpi_value(kpis["total_instructors"], "int"), "subtitle": f"User-mapped: {kpis['mapped_user_count']}", "accent": "navy"},
            {"label": "Avg Teacher Rating" + syn_tag, "value": format_kpi_value(kpis["avg_rating"], "number"), "subtitle": f"Rated: {kpis['rated_instructors']} instructors", "accent": "teal"},
            {"label": "Highest Rating" + syn_tag, "value": format_kpi_value(kpis["highest_rating"], "number"), "subtitle": "Top observed score", "accent": "navy"},
            {"label": "Lowest Rating" + syn_tag, "value": format_kpi_value(kpis["lowest_rating"], "number"), "subtitle": "Minimum observed score", "accent": "teal"},
            {"label": "Avg Experience" + syn_tag, "value": format_kpi_value(kpis["avg_experience"], "number"), "subtitle": "Years of domain experience", "accent": "navy"},
        ]
    )

    st.markdown("---")
    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        st.plotly_chart(
            plot_histogram(filtered, "TeacherRating", "Teacher Rating Distribution", nbins=15, x_label="Teacher Rating"),
            use_container_width=True,
        )
    with r1_c2:
        st.plotly_chart(
            plot_histogram(filtered, "YearsOfExperience", "Experience-wise Instructor Distribution", nbins=15, x_label="Years of Experience"),
            use_container_width=True,
        )

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        st.plotly_chart(
            plot_correlation_scatter(
                filtered,
                "YearsOfExperience",
                "TeacherRating",
                "Years of Experience vs Teacher Rating (Descriptive)",
                color_col="Expertise",
                hover_name="TeacherName",
                x_label="Years of Experience",
                y_label="Teacher Rating",
            ),
            use_container_width=True,
        )
        paired = filtered[["YearsOfExperience", "TeacherRating"]].dropna()
        if len(paired) >= 3 and paired["YearsOfExperience"].std() > 0 and paired["TeacherRating"].std() > 0:
            r_val = paired["YearsOfExperience"].corr(paired["TeacherRating"], method="pearson")
            rho_val = paired["YearsOfExperience"].corr(paired["TeacherRating"], method="spearman")
            st.caption(
                f"Descriptive statistics (n={len(paired)}): Pearson r = {r_val:.3f}, Spearman rho = {rho_val:.3f}. "
                "Note: Correlation does not establish that experience causes higher ratings."
            )
    with r2_c2:
        exp_summary = analyze_expertise_performance(filtered, tx_df)
        st.plotly_chart(
            plot_distribution_bar(
                exp_summary,
                "Expertise",
                "AvgTeacherRating",
                "Expertise vs Average Teacher Rating",
                x_label="Expertise Domain",
                y_label="Average Rating",
            ),
            use_container_width=True,
        )

    r3_c1, r3_c2 = st.columns(2)
    with r3_c1:
        if not exp_summary.empty:
            st.plotly_chart(
                plot_pie_or_donut(exp_summary, "Expertise", "InstructorCount", "Expertise-wise Instructor Share", hole=0.45),
                use_container_width=True,
            )
    with r3_c2:
        st.plotly_chart(
            plot_box(filtered, "Expertise", "TeacherRating", "Instructor Rating Spread by Expertise", x_label="Expertise", y_label="Teacher Rating"),
            use_container_width=True,
        )

    st.subheader("Instructor Leaderboard & Performance Comparison" + syn_tag)
    rated_only = filtered.dropna(subset=["TeacherRating"])
    if rated_only.empty:
        st.info("Insufficient rating data to rank instructors. Add TeacherRating values in Dataset Management.")
    else:
        top_n = st.slider("Top N Instructors to Chart", min_value=5, max_value=max(len(rated_only), 5), value=min(15, len(rated_only)))
        st.plotly_chart(
            plot_ranking_horizontal_bar(
                rated_only,
                "TeacherName",
                "TeacherRating",
                f"Top {top_n} Instructors by Teacher Rating",
                top_n=top_n,
                x_label="Teacher Rating",
            ),
            use_container_width=True,
        )

    s_col, sort_col = st.columns([2, 1])
    search_q = s_col.text_input("Search instructors (ID, Name, Expertise)", key="teacher_search")
    sort_col_choice = sort_col.selectbox(
        "Sort table by",
        options=[c for c in ["RatingRank", "TeacherRating", "YearsOfExperience", "TransactionCount", "TeacherName"] if c in filtered.columns],
    )
    table_df = filtered.copy()
    if search_q:
        q = search_q.strip().lower()
        mask = table_df.apply(lambda col: col.astype(str).str.lower().str.contains(q, regex=False)).any(axis=1)
        table_df = table_df[mask]
    ascending = sort_col_choice in ("RatingRank", "TeacherName")
    if sort_col_choice in table_df.columns:
        table_df = table_df.sort_values(sort_col_choice, ascending=ascending, na_position="last")

    st.dataframe(table_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Filtered Instructor Data (CSV)",
        data=dataframe_to_csv_bytes(table_df),
        file_name="edupro_filtered_instructors.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Instructor Analytics | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()
