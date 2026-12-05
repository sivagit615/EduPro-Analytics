"""
Main Streamlit entry point for the EduPro Analytics Dashboard.

Configures multi-page navigation across Dashboard Overview, User Analytics,
Instructor Analytics, Course Analytics, Transaction Analytics, Dataset
Management, and Data Quality Report, and renders the Dashboard Overview
featuring Phase 10 combined analytics and Phase 11 documented KPIs.
"""

import importlib.util
from pathlib import Path
from typing import Callable
import pandas as pd
import streamlit as st

from analysis import run_combined_analytics
from config import APP_SUBTITLE, APP_TITLE, BASE_DIR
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
    init_session_state,
    inject_custom_css,
    is_synthetic_mode,
    render_kpi_grid,
    render_page_header,
    render_sidebar_controls,
    render_synthetic_banner,
)
from visualizations import (
    plot_box,
    plot_correlation_scatter,
    plot_distribution_bar,
)


def _load_page_callable(relative_path: str | Path) -> Callable[[], None]:
    """Import render_page() cleanly from a numbered page module under pages/."""
    rel_path = Path(relative_path)
    module_path = BASE_DIR / rel_path
    module_name = rel_path.stem
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load page module: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.render_page


def render_dashboard_overview() -> None:
    """Render the Executive Overview with documented KPIs, provenance, and combined analytics."""
    render_page_header(
        "Executive Overview",
        f"{APP_SUBTITLE} — Dynamic KPIs, Dataset Separation, and Cross-Entity Analytics",
    )
    render_synthetic_banner("Executive Overview")
    sheets = get_active_sheets()
    cfg = get_validation_config()
    confirmed_enrollments = bool(st.session_state.get("transactions_are_enrollments", False))
    syn_flag = is_synthetic_mode()
    syn_suffix = " [Synthetic]" if syn_flag else ""

    users_df = sheets.get("Users", pd.DataFrame())
    teachers_df = sheets.get("Teachers", pd.DataFrame())
    courses_df = sheets.get("Courses", pd.DataFrame())
    tx_df = sheets.get("Transactions", pd.DataFrame())

    u_kpis = calculate_user_kpis(users_df)
    t_kpis = calculate_instructor_kpis(teachers_df, courses_df, tx_df)
    c_kpis = calculate_course_kpis(courses_df, tx_df)
    tx_kpis = calculate_transaction_kpis(tx_df)

    # Top Executive KPI Row (Equal-height responsive grid)
    tx_title = ("Enrollments" if confirmed_enrollments else "Transactions") + syn_suffix
    render_kpi_grid(
        [
            {
                "label": "Original Users",
                "value": format_kpi_value(u_kpis["total_users"], "int"),
                "subtitle": f"Unique: {u_kpis['unique_users']:,} (Real)" if not users_df.empty else "Not loaded in this mode",
                "accent": "navy",
            },
            {
                "label": "Instructors" + syn_suffix,
                "value": format_kpi_value(t_kpis["total_instructors"], "int"),
                "subtitle": f"Avg Exp: {format_kpi_value(t_kpis['avg_experience'])} yrs",
                "accent": "teal",
            },
            {
                "label": "Average Teacher Rating",
                "value": format_kpi_value(t_kpis["avg_rating"]),
                "subtitle": f"Scale {cfg.rating_min:.0f}–{cfg.rating_max:.0f}" + (" (Synthetic)" if syn_flag else ""),
                "accent": "navy",
            },
            {
                "label": "Courses" + syn_suffix,
                "value": format_kpi_value(c_kpis["total_courses"], "int"),
                "subtitle": f"{c_kpis['categories_count']} categories",
                "accent": "teal",
            },
            {
                "label": "Average Course Rating",
                "value": format_kpi_value(c_kpis["avg_rating"]),
                "subtitle": f"Scale {cfg.rating_min:.0f}–{cfg.rating_max:.0f}" + (" (Synthetic)" if syn_flag else ""),
                "accent": "navy",
            },
            {
                "label": tx_title,
                "value": format_kpi_value(tx_kpis["total_transactions"], "int"),
                "subtitle": format_kpi_value(tx_kpis["total_amount"], "currency") if tx_kpis["has_amount"] else "Volume count",
                "accent": "teal",
            },
        ]
    )

    st.markdown("---")

    # Data Provenance & Transparency Panel
    with st.expander("Data Provenance, Separation & Missing Information", expanded=False):
        meta = st.session_state.get("dataset_meta", {})
        p1, p2 = st.columns(2)
        with p1:
            st.markdown("**Active Dataset Source**")
            st.markdown(
                f"- **Selected Mode:** `{st.session_state.get('data_mode')}`\n"
                f"- **Original Users Source (Read-Only):** `{meta.get('original_path') or 'Not loaded in this mode'}`\n"
                f"- **Synthetic CSV Directory:** `{meta.get('synthetic_dir') or 'Not loaded in this mode'}`"
            )
        with p2:
            st.markdown("**Strict Entity Separation**")
            st.markdown(
                f"- **Original Real Users:** {len(users_df):,} records (never converted into instructors)\n"
                f"- **Synthetic Instructors / Courses / Transactions:** {len(teachers_df):,} / {len(courses_df):,} / {len(tx_df):,}\n"
                "- **Disclosure:** Synthetic metrics are demonstration-only and never reported as actual EduPro performance."
            )

    # Phase 11: Documented KPIs
    st.subheader("Documented Key Performance Indicators (Formulas & Availability)")
    documented_kpis = calculate_documented_kpis(
        teachers_df,
        courses_df,
        tx_df,
        config=cfg,
        transactions_represent_enrollments=confirmed_enrollments,
    )
    for kpi in documented_kpis:
        badge = "Available" if kpi["status"] == "Available" else "Insufficient Data"
        with st.expander(f"{kpi['name']} — {kpi['formatted_value']} [{badge}]", expanded=False):
            c_left, c_right = st.columns(2)
            c_left.markdown(f"**Formula**\n\n`{kpi['formula']}`")
            c_right.markdown(f"**Required Columns**\n\n`{kpi['required_columns']}`")
            st.markdown(f"**Description & Limitations:** {kpi['description']}")

    st.markdown("---")
    # Phase 10: Combined Analytics
    st.subheader("Combined Cross-Entity Analytics (Non-Causal Evaluation)")
    st.caption(
        "All cross-table metrics report descriptive statistical associations only. "
        "Correlation never implies causation."
    )
    combined = run_combined_analytics(teachers_df, courses_df, tx_df)

    c_row1_1, c_row1_2 = st.columns(2)
    with c_row1_1:
        item = combined["teacher_vs_course_rating"]
        if item["status"] == "Available":
            st.plotly_chart(
                plot_correlation_scatter(
                    item["data"],
                    "TeacherRating",
                    "AvgLinkedCourseRating",
                    item["title"],
                    hover_name="TeacherName",
                    x_label="Teacher Rating",
                    y_label="Avg Linked Course Rating",
                ),
                use_container_width=True,
            )
            st.caption(f"{item['summary']} {item['caveat']}")
        else:
            st.info(f"**{item['title']}**: {item['message']}")

    with c_row1_2:
        item = combined["instructor_vs_transactions"]
        if item["status"] == "Available":
            st.plotly_chart(
                plot_correlation_scatter(
                    item["data"],
                    "TeacherRating",
                    "TransactionCount",
                    item["title"],
                    color_col="Expertise",
                    hover_name="TeacherName",
                    x_label="Teacher Rating",
                    y_label="Transaction Count",
                ),
                use_container_width=True,
            )
            st.caption(f"{item['summary']} {item['caveat']}")
        else:
            st.info(f"**{item['title']}**: {item['message']}")

    c_row2_1, c_row2_2 = st.columns(2)
    with c_row2_1:
        item = combined["category_vs_rating"]
        if item["status"] == "Available":
            st.plotly_chart(
                plot_distribution_bar(
                    item["data"],
                    "CourseCategory",
                    "AvgCourseRating",
                    item["title"],
                    x_label="Course Category",
                    y_label="Average Course Rating",
                ),
                use_container_width=True,
            )
            st.caption(f"{item['summary']} {item['caveat']}")
        else:
            st.info(f"**{item['title']}**: {item['message']}")

    with c_row2_2:
        item = combined["level_vs_rating"]
        if item["status"] == "Available":
            st.plotly_chart(
                plot_box(
                    courses_df,
                    "CourseLevel",
                    "CourseRating",
                    item["title"],
                    x_label="Course Level",
                    y_label="Course Rating",
                ),
                use_container_width=True,
            )
            st.caption(f"{item['summary']} {item['caveat']}")
        else:
            st.info(f"**{item['title']}**: {item['message']}")

    c_row3_1, c_row3_2 = st.columns(2)
    with c_row3_1:
        item = combined["expertise_vs_performance"]
        if item["status"] == "Available":
            st.plotly_chart(
                plot_distribution_bar(
                    item["data"],
                    "Expertise",
                    "AvgTeacherRating",
                    item["title"],
                    x_label="Instructor Expertise",
                    y_label="Average Teacher Rating",
                ),
                use_container_width=True,
            )
            st.caption(f"{item['summary']} {item['caveat']}")
        else:
            st.info(f"**{item['title']}**: {item['message']}")

    with c_row3_2:
        item = combined["experience_vs_performance"]
        if item["status"] == "Available":
            st.plotly_chart(
                plot_correlation_scatter(
                    item["data"],
                    "YearsOfExperience",
                    "TeacherRating",
                    item["title"],
                    color_col="Expertise",
                    hover_name="TeacherName",
                    x_label="Years of Experience",
                    y_label="Teacher Rating",
                ),
                use_container_width=True,
            )
            st.caption(f"{item['summary']} {item['caveat']}")
        else:
            st.info(f"**{item['title']}**: {item['message']}")


def main() -> None:
    """Configure Streamlit app, navigation, and shared sidebar."""
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    init_session_state()
    inject_custom_css()
    render_sidebar_controls()

    pages = [
        st.Page(render_dashboard_overview, title="Executive Overview", icon=":material/dashboard:", default=True),
        st.Page(_load_page_callable("pages/1_User_Overview.py"), title="User Analytics", icon=":material/group:", url_path="user-analytics"),
        st.Page(_load_page_callable("pages/2_Instructor_Analytics.py"), title="Instructor Analytics", icon=":material/school:", url_path="instructor-analytics"),
        st.Page(_load_page_callable("pages/3_Course_Analytics.py"), title="Course Analytics", icon=":material/menu_book:", url_path="course-analytics"),
        st.Page(_load_page_callable("pages/7_Experience_Analytics.py"), title="Experience Analytics", icon=":material/work_history:", url_path="experience-analytics"),
        st.Page(_load_page_callable("pages/8_Expertise_Analytics.py"), title="Expertise Analytics", icon=":material/psychology:", url_path="expertise-analytics"),
        st.Page(_load_page_callable("pages/4_Transaction_Analytics.py"), title="Transaction Analytics", icon=":material/receipt_long:", url_path="transaction-analytics"),
        st.Page(_load_page_callable("pages/5_Dataset_Management.py"), title="Dataset Management", icon=":material/edit_note:", url_path="dataset-management"),
        st.Page(_load_page_callable("pages/6_Data_Quality.py"), title="Data Quality Report", icon=":material/verified:", url_path="data-quality"),
        st.Page(_load_page_callable("pages/9_Research_Reports.py"), title="Research Reports", icon=":material/analytics:", url_path="research-reports"),
    ]
    nav = st.navigation(pages)
    nav.run()


if __name__ == "__main__":
    main()
