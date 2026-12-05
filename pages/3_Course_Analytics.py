"""
Course Analytics page for EduPro Analytics.

Evaluates course quality ratings, category and level distributions,
category-by-level rating heatmaps, pricing/duration patterns (when present),
and ranked course catalogs with filtering and CSV export.
"""

import pandas as pd
import streamlit as st

from analysis import analyze_course_groupings, evaluate_course_quality
from kpi_calculations import calculate_course_kpis, format_kpi_value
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
    plot_histogram,
    plot_pie_or_donut,
    plot_ranking_horizontal_bar,
)


def render_page() -> None:
    """Render the Course Analytics page."""
    render_page_header(
        "Course Analytics",
        "Course quality ratings, category-by-level heatmaps, and ranked course leaderboards.",
    )
    render_synthetic_banner("Course Analytics")
    sheets = get_active_sheets()
    courses_df = sheets.get("Courses", pd.DataFrame()).copy()
    tx_df = sheets.get("Transactions", pd.DataFrame())

    if courses_df.empty:
        st.info(
            "No course records are loaded under 'Original Users Dataset' mode. "
            "Switch to 'Synthetic Instructor and Course Dataset' or 'Combined Demo View' in the sidebar."
        )
        return

    quality_df = evaluate_course_quality(courses_df, tx_df)

    with st.expander("Interactive Course Filters", expanded=True):
        f1, f2, f3, f4 = st.columns([2, 1.5, 1.5, 2])
        cats = sorted(quality_df["CourseCategory"].dropna().astype(str).unique().tolist())
        sel_cats = f1.multiselect("Course Category", options=cats, default=cats)

        lvls = sorted(quality_df["CourseLevel"].dropna().astype(str).unique().tolist())
        sel_lvls = f2.multiselect("Course Level", options=lvls, default=lvls)

        if "CourseType" in quality_df.columns and quality_df["CourseType"].dropna().nunique() > 0:
            ctypes = sorted(quality_df["CourseType"].dropna().astype(str).unique().tolist())
            sel_types = f3.multiselect("Course Type", options=ctypes, default=ctypes)
        else:
            sel_types = []
            f3.caption("CourseType not populated.")

        valid_rat = quality_df["CourseRating"].dropna()
        if not valid_rat.empty and valid_rat.min() < valid_rat.max():
            rat_range = f4.slider(
                "Course Rating",
                min_value=float(round(valid_rat.min(), 2)),
                max_value=float(round(valid_rat.max(), 2)),
                value=(float(round(valid_rat.min(), 2)), float(round(valid_rat.max(), 2))),
                step=0.05,
            )
        else:
            rat_range = None
            f4.caption("Rating filter unavailable.")

    filtered = quality_df.copy()
    if sel_cats:
        filtered = filtered[filtered["CourseCategory"].astype(str).isin(sel_cats)]
    if sel_lvls:
        filtered = filtered[filtered["CourseLevel"].astype(str).isin(sel_lvls)]
    if sel_types and "CourseType" in filtered.columns:
        filtered = filtered[filtered["CourseType"].astype(str).isin(sel_types)]
    if rat_range is not None:
        filtered = filtered[
            filtered["CourseRating"].isna()
            | ((filtered["CourseRating"] >= rat_range[0]) & (filtered["CourseRating"] <= rat_range[1]))
        ]

    kpis = calculate_course_kpis(filtered, tx_df)
    syn_tag = " [Synthetic]" if is_synthetic_mode() else ""
    render_kpi_grid(
        [
            {"label": "Total Courses" + syn_tag, "value": format_kpi_value(kpis["total_courses"], "int"), "subtitle": f"{kpis['categories_count']} categories", "accent": "navy"},
            {"label": "Avg Course Rating" + syn_tag, "value": format_kpi_value(kpis["avg_rating"], "number"), "subtitle": f"Rated: {kpis['rated_courses']} courses", "accent": "teal"},
            {
                "label": "Highest-Rated Course" + syn_tag,
                "value": format_kpi_value(kpis["highest_rating"], "number"),
                "subtitle": kpis["highest_rated_course"] or "No rated courses",
                "accent": "navy",
            },
            {
                "label": "Lowest-Rated Course" + syn_tag,
                "value": format_kpi_value(kpis["lowest_rating"], "number"),
                "subtitle": kpis["lowest_rated_course"] or "No rated courses",
                "accent": "teal",
            },
            {
                "label": "Avg Course Price" + syn_tag,
                "value": format_kpi_value(kpis["avg_price"], "currency") if kpis["avg_price"] is not None else "N/A",
                "subtitle": f"Avg Duration: {kpis['avg_duration']} hrs" if kpis["avg_duration"] is not None else "Duration N/A",
                "accent": "navy",
            },
        ]
    )

    st.markdown("---")
    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        st.plotly_chart(
            plot_histogram(filtered, "CourseRating", "Course Rating Distribution", nbins=15, x_label="Course Rating"),
            use_container_width=True,
        )
    with r1_c2:
        lvl_summary = analyze_course_groupings(filtered, "CourseLevel", tx_df)
        st.plotly_chart(
            plot_pie_or_donut(lvl_summary, "CourseLevel", "CourseCount", "Course Level Distribution", hole=0.45),
            use_container_width=True,
        )

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        cat_summary = analyze_course_groupings(filtered, "CourseCategory", tx_df)
        st.plotly_chart(
            plot_distribution_bar(
                cat_summary,
                "CourseCategory",
                "AvgCourseRating",
                "Average Course Rating by Category",
                x_label="Course Category",
                y_label="Average Rating",
            ),
            use_container_width=True,
        )
    with r2_c2:
        st.plotly_chart(
            plot_distribution_bar(
                lvl_summary,
                "CourseLevel",
                "AvgCourseRating",
                "Average Course Rating by Level",
                x_label="Course Level",
                y_label="Average Rating",
            ),
            use_container_width=True,
        )

    r3_c1, r3_c2 = st.columns(2)
    with r3_c1:
        st.plotly_chart(
            plot_box(filtered, "CourseLevel", "CourseRating", "Course Rating Spread by Level", x_label="Course Level", y_label="Course Rating"),
            use_container_width=True,
        )
    with r3_c2:
        st.plotly_chart(
            plot_heatmap(
                filtered,
                "CourseLevel",
                "CourseCategory",
                "CourseRating",
                "Heatmap: Mean Course Rating (Category vs Level)",
                aggfunc="mean",
                z_label="Mean Rating",
            ),
            use_container_width=True,
        )

    if filtered["CourseRating"].notna().any():
        st.subheader("Course Quality Leaderboard" + syn_tag)
        top_n = st.slider("Top N Courses", min_value=5, max_value=max(len(filtered.dropna(subset=["CourseRating"])), 5), value=min(12, len(filtered)))
        st.plotly_chart(
            plot_ranking_horizontal_bar(
                filtered,
                "CourseName",
                "CourseRating",
                f"Top {top_n} Courses by Quality Rating",
                top_n=top_n,
                x_label="Course Rating",
            ),
            use_container_width=True,
        )

    st.plotly_chart(
        plot_heatmap(
            filtered,
            "CourseLevel",
            "CourseCategory",
            "TransactionCount",
            "Heatmap: Transaction Volume (Category vs Level)",
            aggfunc="sum",
            z_label="Transactions",
        ),
        use_container_width=True,
    )

    st.subheader("Course Catalog & Quality Leaderboard Table")
    s_col, sort_col = st.columns([2, 1])
    search_q = s_col.text_input("Search courses (ID, Name, Category, Level)", key="course_search")
    sort_by = sort_col.selectbox(
        "Sort by",
        options=[c for c in ["RatingRank", "CourseRating", "TransactionCount", "CoursePrice", "CourseName"] if c in filtered.columns],
    )
    table_df = filtered.copy()
    if search_q:
        q = search_q.strip().lower()
        mask = table_df.apply(lambda col: col.astype(str).str.lower().str.contains(q, regex=False)).any(axis=1)
        table_df = table_df[mask]
    if sort_by in table_df.columns:
        table_df = table_df.sort_values(sort_by, ascending=(sort_by in ("RatingRank", "CourseName")), na_position="last")

    st.dataframe(table_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Filtered Course Data (CSV)",
        data=dataframe_to_csv_bytes(table_df),
        file_name="edupro_filtered_courses.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Course Analytics | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()
