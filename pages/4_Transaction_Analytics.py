"""
Transaction Analytics page for EduPro Analytics.

Analyzes platform transaction activity across instructors, courses, categories,
levels, and optional date/payment dimensions while respecting confirmed
business definitions (transactions vs validated enrollments).
"""

import pandas as pd
import streamlit as st

from analysis import analyze_transaction_trends, enrich_transactions
from kpi_calculations import calculate_transaction_kpis, format_kpi_value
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
    plot_distribution_bar,
    plot_histogram,
    plot_pie_or_donut,
    plot_ranking_horizontal_bar,
    plot_time_series,
)


def render_page() -> None:
    """Render the Transaction Analytics page."""
    confirmed_enrollments = bool(st.session_state.get("transactions_are_enrollments", False))
    activity_label = "Enrollments (Confirmed 1:1)" if confirmed_enrollments else "Transactions"

    render_page_header(
        "Transaction Analytics",
        f"Volume and popularity breakdown across instructors, courses, categories, and levels ({activity_label}).",
    )
    render_synthetic_banner("Transaction Analytics")
    if not confirmed_enrollments:
        st.info(
            "Business Definition Notice: Records are currently reported as **Transaction Counts** rather than "
            "confirmed student enrollments. Enable *Confirm 1 Transaction = 1 Enrollment* in the sidebar if validated."
        )

    sheets = get_active_sheets()
    tx_df = sheets.get("Transactions", pd.DataFrame()).copy()
    courses_df = sheets.get("Courses", pd.DataFrame())
    teachers_df = sheets.get("Teachers", pd.DataFrame())

    if tx_df.empty:
        st.info(
            "No transaction records are loaded under 'Original Users Dataset' mode. "
            "Switch to 'Synthetic Instructor and Course Dataset' or 'Combined Demo View' in the sidebar."
        )
        return

    enriched = enrich_transactions(tx_df, courses_df, teachers_df)

    with st.expander("Interactive Transaction Filters", expanded=True):
        f1, f2, f3, f4 = st.columns([1.8, 1.5, 2, 1.7])
        cats = sorted(enriched["CourseCategory"].dropna().astype(str).unique().tolist()) if "CourseCategory" in enriched.columns else []
        sel_cats = f1.multiselect("Course Category", options=cats, default=cats)

        lvls = sorted(enriched["CourseLevel"].dropna().astype(str).unique().tolist()) if "CourseLevel" in enriched.columns else []
        sel_lvls = f2.multiselect("Course Level", options=lvls, default=lvls)

        teachers_list = sorted(enriched["TeacherName"].dropna().astype(str).unique().tolist()) if "TeacherName" in enriched.columns else []
        sel_teachers = f3.multiselect("Instructor (optional subset)", options=teachers_list, default=[])

        min_course_tx = f4.number_input("Min Course Transaction Count", min_value=1, value=1, step=1)

    filtered = enriched.copy()
    if sel_cats and "CourseCategory" in filtered.columns:
        filtered = filtered[filtered["CourseCategory"].astype(str).isin(sel_cats)]
    if sel_lvls and "CourseLevel" in filtered.columns:
        filtered = filtered[filtered["CourseLevel"].astype(str).isin(sel_lvls)]
    if sel_teachers and "TeacherName" in filtered.columns:
        filtered = filtered[filtered["TeacherName"].astype(str).isin(sel_teachers)]
    if min_course_tx > 1 and "CourseID" in filtered.columns:
        counts_per_course = filtered["CourseID"].value_counts()
        keep_courses = counts_per_course[counts_per_course >= min_course_tx].index
        filtered = filtered[filtered["CourseID"].isin(keep_courses)]

    kpis = calculate_transaction_kpis(filtered)
    syn_tag = " [Synthetic]" if is_synthetic_mode() else ""
    render_kpi_grid(
        [
            {"label": f"Total {activity_label}{syn_tag}", "value": format_kpi_value(kpis["total_transactions"], "int"), "subtitle": "Filtered activity count", "accent": "navy"},
            {"label": "Active Instructors" + syn_tag, "value": format_kpi_value(kpis["unique_teachers"], "int"), "subtitle": "Instructors with transactions", "accent": "teal"},
            {"label": "Active Courses" + syn_tag, "value": format_kpi_value(kpis["unique_courses"], "int"), "subtitle": "Courses with transactions", "accent": "navy"},
            {"label": "Active Users", "value": format_kpi_value(kpis["unique_users"], "int"), "subtitle": "Distinct UserIDs in slice", "accent": "teal"},
            {
                "label": "Total Amount",
                "value": format_kpi_value(kpis["total_amount"], "currency") if kpis["has_amount"] else "Not available",
                "subtitle": f"Avg: {format_kpi_value(kpis['avg_amount'], 'currency')}" if kpis["has_amount"] else "Amount not in synthetic CSV",
                "accent": "navy",
            },
        ]
    )

    st.markdown("---")
    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        by_teacher = (
            filtered.groupby(["TeacherID", "TeacherName"], dropna=False)["TransactionID"]
            .count()
            .reset_index(name="TransactionCount")
            .sort_values("TransactionCount", ascending=False)
        )
        by_teacher["Label"] = by_teacher.apply(
            lambda r: f"{r['TeacherName']} ({r['TeacherID']})" if pd.notna(r.get("TeacherName")) else str(r["TeacherID"]),
            axis=1,
        )
        st.plotly_chart(
            plot_ranking_horizontal_bar(
                by_teacher,
                "Label",
                "TransactionCount",
                f"Top 15 Instructors by {activity_label}",
                top_n=15,
                x_label=activity_label,
            ),
            use_container_width=True,
        )
    with r1_c2:
        by_course = (
            filtered.groupby(["CourseID", "CourseName"], dropna=False)["TransactionID"]
            .count()
            .reset_index(name="TransactionCount")
            .sort_values("TransactionCount", ascending=False)
        )
        by_course["Label"] = by_course.apply(
            lambda r: f"{r['CourseName']} ({r['CourseID']})" if pd.notna(r.get("CourseName")) else str(r["CourseID"]),
            axis=1,
        )
        st.plotly_chart(
            plot_ranking_horizontal_bar(
                by_course,
                "Label",
                "TransactionCount",
                f"Top 15 Courses by {activity_label} (Popularity)",
                top_n=15,
                x_label=activity_label,
            ),
            use_container_width=True,
        )

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        if "CourseCategory" in filtered.columns:
            by_cat = (
                filtered.groupby("CourseCategory", dropna=False)["TransactionID"]
                .count()
                .reset_index(name="TransactionCount")
                .sort_values("TransactionCount", ascending=False)
            )
            st.plotly_chart(
                plot_distribution_bar(
                    by_cat,
                    "CourseCategory",
                    "TransactionCount",
                    f"{activity_label} by Course Category",
                    x_label="Course Category",
                    y_label=activity_label,
                ),
                use_container_width=True,
            )
    with r2_c2:
        if "CourseLevel" in filtered.columns:
            by_lvl = (
                filtered.groupby("CourseLevel", dropna=False)["TransactionID"]
                .count()
                .reset_index(name="TransactionCount")
                .sort_values("TransactionCount", ascending=False)
            )
            st.plotly_chart(
                plot_pie_or_donut(by_lvl, "CourseLevel", "TransactionCount", f"{activity_label} Share by Course Level", hole=0.45),
                use_container_width=True,
            )

    # Distributions of transaction counts across all instructors & courses
    dist_c1, dist_c2 = st.columns(2)
    with dist_c1:
        st.plotly_chart(
            plot_histogram(
                by_teacher,
                "TransactionCount",
                f"Distribution of {activity_label} Across Instructors",
                nbins=20,
                x_label=f"{activity_label} per Instructor",
            ),
            use_container_width=True,
        )
    with dist_c2:
        st.plotly_chart(
            plot_histogram(
                by_course,
                "TransactionCount",
                f"Distribution of {activity_label} Across Courses",
                nbins=20,
                x_label=f"{activity_label} per Course",
            ),
            use_container_width=True,
        )

    # Optional time-series and payment method when present in dataset
    has_dates = "TransactionDate" in filtered.columns and not filtered["TransactionDate"].dropna().empty
    has_pay = "PaymentMethod" in filtered.columns and not filtered["PaymentMethod"].dropna().empty
    if has_dates or has_pay:
        r3_c1, r3_c2 = st.columns(2)
        with r3_c1:
            if has_dates:
                trend_df = analyze_transaction_trends(filtered, courses_df, teachers_df)
                if "YearMonth" in trend_df.columns:
                    st.plotly_chart(
                        plot_time_series(
                            trend_df,
                            "YearMonth",
                            "TransactionCount",
                            f"Monthly {activity_label} Trend",
                            y_label=activity_label,
                        ),
                        use_container_width=True,
                    )
        with r3_c2:
            if has_pay:
                pay_df = (
                    filtered.groupby("PaymentMethod", dropna=False)["TransactionID"]
                    .count()
                    .reset_index(name="TransactionCount")
                )
                st.plotly_chart(
                    plot_pie_or_donut(pay_df, "PaymentMethod", "TransactionCount", "Transactions by Payment Method", hole=0.45),
                    use_container_width=True,
                )

    st.subheader("Transaction Records Explorer")
    s_col, _ = st.columns([2, 1])
    search_q = s_col.text_input("Search transactions (TransactionID, Course, Teacher, UserID)", key="tx_search")
    display_df = filtered.copy()
    if search_q:
        q = search_q.strip().lower()
        mask = display_df.apply(lambda col: col.astype(str).str.lower().str.contains(q, regex=False)).any(axis=1)
        display_df = display_df[mask]

    st.dataframe(display_df.head(500), use_container_width=True, hide_index=True)
    if len(display_df) > 500:
        st.caption(f"Showing first 500 of {len(display_df):,} matching transactions. Use CSV download for full export.")

    st.download_button(
        "Download Filtered Transaction Data (CSV)",
        data=dataframe_to_csv_bytes(display_df),
        file_name="edupro_filtered_transactions.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    st.set_page_config(page_title="Transaction Analytics | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()
