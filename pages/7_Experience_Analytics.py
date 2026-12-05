"""
Experience Analytics page for EduPro Analytics.

Examines instructor tenure distributions, experience brackets, experience-vs-rating
scatter plots with Pearson/Spearman descriptive correlations (non-causal), and
experience vs transaction volume across instructors.
"""

import pandas as pd
import streamlit as st

from analysis import evaluate_instructor_performance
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
)

EXP_BRACKETS = ["0–2 yrs", "3–5 yrs", "6–10 yrs", "11–15 yrs", "16+ yrs"]


def _experience_bracket(years: float | int | None) -> str:
    """Bucket YearsOfExperience into readable tenure intervals."""
    if years is None or pd.isna(years):
        return "Unknown"
    y = float(years)
    if y <= 2:
        return "0–2 yrs"
    if y <= 5:
        return "3–5 yrs"
    if y <= 10:
        return "6–10 yrs"
    if y <= 15:
        return "11–15 yrs"
    return "16+ yrs"


def render_page() -> None:
    """Render the Experience Analytics page."""
    render_page_header(
        "Experience Analytics",
        "Instructor tenure profiles, experience brackets, and descriptive experience-vs-rating analysis.",
    )
    render_synthetic_banner("Experience Analytics")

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
    perf_df["ExperienceBracket"] = perf_df["YearsOfExperience"].apply(_experience_bracket)

    with st.expander("Interactive Experience Filters", expanded=True):
        f1, f2, f3, f4 = st.columns([2, 1.5, 2, 2])
        domains = sorted(perf_df["Expertise"].dropna().astype(str).unique().tolist())
        sel_domains = f1.multiselect("Expertise", options=domains, default=domains)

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
            f3.caption("Experience range unavailable.")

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
            f4.caption("Rating range unavailable.")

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
    paired = filtered[["YearsOfExperience", "TeacherRating"]].dropna()
    pearson_r = (
        float(paired["YearsOfExperience"].corr(paired["TeacherRating"], method="pearson"))
        if len(paired) >= 3 and paired["YearsOfExperience"].std() > 0 and paired["TeacherRating"].std() > 0
        else None
    )
    spearman_rho = (
        float(paired["YearsOfExperience"].corr(paired["TeacherRating"], method="spearman"))
        if len(paired) >= 3 and paired["YearsOfExperience"].std() > 0 and paired["TeacherRating"].std() > 0
        else None
    )

    tag = " [Synthetic]" if is_synthetic_mode() else ""
    exp_series = filtered["YearsOfExperience"].dropna()
    span = f"{int(exp_series.min())}–{int(exp_series.max())} yrs" if not exp_series.empty else "N/A"
    render_kpi_grid(
        [
            {"label": "Instructors" + tag, "value": format_kpi_value(kpis["total_instructors"], "int"), "subtitle": "Filtered count", "accent": "navy"},
            {"label": "Avg Experience" + tag, "value": format_kpi_value(kpis["avg_experience"]), "subtitle": "Years across selection", "accent": "teal"},
            {"label": "Experience Span" + tag, "value": span, "subtitle": "Min to max years", "accent": "navy"},
            {"label": "Pearson r (Exp vs Rating)", "value": f"{pearson_r:.3f}" if pearson_r is not None else "Insufficient", "subtitle": "Descriptive only (non-causal)", "accent": "teal"},
            {"label": "Spearman rho (Exp vs Rating)", "value": f"{spearman_rho:.3f}" if spearman_rho is not None else "Insufficient", "subtitle": "Rank-order association", "accent": "navy"},
        ]
    )

    st.markdown("---")
    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        st.plotly_chart(
            plot_correlation_scatter(
                filtered,
                "YearsOfExperience",
                "TeacherRating",
                "Experience vs Teacher Rating (Descriptive Scatter)",
                color_col="Expertise",
                hover_name="TeacherName",
                x_label="Years of Experience",
                y_label="Teacher Rating",
            ),
            use_container_width=True,
        )
        st.caption("Descriptive association only — years of experience does not imply causal rating improvement.")
    with r1_c2:
        st.plotly_chart(
            plot_correlation_scatter(
                filtered,
                "YearsOfExperience",
                "TransactionCount",
                "Experience vs Transaction Count",
                color_col="Expertise",
                hover_name="TeacherName",
                x_label="Years of Experience",
                y_label="Transaction Count",
            ),
            use_container_width=True,
        )

    bracket_summary = (
        filtered.groupby("ExperienceBracket", dropna=False)
        .agg(
            InstructorCount=("TeacherID", "count"),
            AvgTeacherRating=("TeacherRating", "mean"),
            TotalTransactions=("TransactionCount", "sum"),
        )
        .reset_index()
    )
    order_map = {lbl: idx for idx, lbl in enumerate(EXP_BRACKETS)}
    bracket_summary["_ord"] = bracket_summary["ExperienceBracket"].map(lambda x: order_map.get(x, 99))
    bracket_summary = bracket_summary.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)
    bracket_summary["AvgTeacherRating"] = bracket_summary["AvgTeacherRating"].round(2)

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        st.plotly_chart(
            plot_distribution_bar(
                bracket_summary,
                "ExperienceBracket",
                "AvgTeacherRating",
                "Average Teacher Rating by Experience Bracket",
                x_label="Experience Bracket",
                y_label="Avg Teacher Rating",
            ),
            use_container_width=True,
        )
    with r2_c2:
        st.plotly_chart(
            plot_box(
                filtered,
                "ExperienceBracket",
                "TeacherRating",
                "Rating Spread Across Experience Brackets",
                x_label="Experience Bracket",
                y_label="Teacher Rating",
            ),
            use_container_width=True,
        )

    r3_c1, r3_c2 = st.columns([1.2, 1])
    with r3_c1:
        st.plotly_chart(
            plot_histogram(filtered, "YearsOfExperience", "Years of Experience Distribution", nbins=16, x_label="Years of Experience"),
            use_container_width=True,
        )
    with r3_c2:
        st.subheader("Experience Bracket Summary")
        st.dataframe(bracket_summary, use_container_width=True, hide_index=True)

    st.download_button(
        "Download Filtered Experience Data (CSV)",
        data=dataframe_to_csv_bytes(filtered),
        file_name="edupro_experience_analytics.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Experience Analytics | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()

