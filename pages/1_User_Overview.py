"""
User Analytics page for EduPro Analytics.

Displays learner/user KPIs, demographic breakdowns, age-group comparisons,
email domain distributions, email validation checks, and a privacy-masked
searchable directory with CSV export.
"""

import pandas as pd
import streamlit as st

from analysis import (
    analyze_user_demographics,
    build_masked_user_directory,
    summarize_email_domains,
    summarize_user_age_groups,
)
from config import AGE_GROUP_LABELS
from kpi_calculations import calculate_user_kpis, format_kpi_value
from ui_helpers import (
    get_active_sheets,
    inject_custom_css,
    render_kpi_grid,
    render_page_header,
    render_sidebar_controls,
)
from utils import categorize_age, dataframe_to_csv_bytes, is_valid_email
from visualizations import (
    plot_box,
    plot_distribution_bar,
    plot_histogram,
    plot_pie_or_donut,
)


def render_page() -> None:
    """Render the User Analytics page."""
    render_page_header(
        "User Analytics",
        "Demographic distribution, documented age-group segmentation, and email quality diagnostics.",
        badge_text="Source: Original Real Users Dataset (Protected)",
    )
    sheets = get_active_sheets()
    users_df = sheets.get("Users", pd.DataFrame()).copy()

    if users_df.empty:
        st.info(
            "No user records are loaded in 'Synthetic Instructor and Course Dataset' mode. "
            "Select 'Original Users Dataset' or 'Combined Demo View' in the sidebar to inspect real Users."
        )
        return

    users_df["AgeNum"] = pd.to_numeric(users_df["Age"], errors="coerce")
    users_df["AgeGroup"] = users_df["AgeNum"].apply(categorize_age)
    users_df["EmailValid"] = users_df["Email"].apply(is_valid_email) if "Email" in users_df.columns else False

    with st.expander("Interactive User Filters", expanded=True):
        f1, f2, f3, f4 = st.columns([2, 2, 2, 2])
        valid_ages = users_df["AgeNum"].dropna()
        min_a = int(valid_ages.min()) if not valid_ages.empty else 10
        max_a = int(valid_ages.max()) if not valid_ages.empty else 100
        if min_a < max_a:
            age_range = f1.slider("Age Range", min_value=min_a, max_value=max_a, value=(min_a, max_a))
        else:
            age_range = (min_a, max_a)
            f1.info(f"Single age present: {min_a}")

        genders = sorted(users_df["Gender"].dropna().astype(str).unique().tolist())
        sel_genders = f2.multiselect("Gender", options=genders, default=genders)

        present_groups = [g for g in AGE_GROUP_LABELS if g in users_df["AgeGroup"].unique()] + [
            g for g in users_df["AgeGroup"].unique() if g not in AGE_GROUP_LABELS
        ]
        sel_groups = f3.multiselect("Age Group", options=present_groups, default=present_groups)

        email_filter = f4.selectbox("Email Validity", options=["All", "Valid Only", "Invalid / Missing Only"])

    filtered = users_df.copy()
    filtered = filtered[
        (filtered["AgeNum"].isna())
        | ((filtered["AgeNum"] >= age_range[0]) & (filtered["AgeNum"] <= age_range[1]))
    ]
    if sel_genders:
        filtered = filtered[filtered["Gender"].astype(str).isin(sel_genders)]
    if sel_groups:
        filtered = filtered[filtered["AgeGroup"].isin(sel_groups)]
    if email_filter == "Valid Only":
        filtered = filtered[filtered["EmailValid"]]
    elif email_filter == "Invalid / Missing Only":
        filtered = filtered[~filtered["EmailValid"]]

    kpis = calculate_user_kpis(filtered)
    render_kpi_grid(
        [
            {"label": "Total Users", "value": format_kpi_value(kpis["total_users"], "int"), "subtitle": "Filtered records", "accent": "navy"},
            {"label": "Unique UserIDs", "value": format_kpi_value(kpis["unique_users"], "int"), "subtitle": "Distinct identifiers", "accent": "teal"},
            {
                "label": "Average Age",
                "value": format_kpi_value(kpis["avg_age"], "number"),
                "subtitle": f"Min {kpis['min_age']} | Max {kpis['max_age']}" if kpis["avg_age"] is not None else "No numeric ages",
                "accent": "navy",
            },
            {
                "label": "Valid Emails",
                "value": format_kpi_value(kpis["valid_email_count"], "int"),
                "subtitle": f"{format_kpi_value(kpis['valid_email_pct'], 'pct')} valid rate",
                "accent": "teal",
            },
            {
                "label": "Age Range Span",
                "value": f"{int(kpis['min_age'])}–{int(kpis['max_age'])}" if kpis["min_age"] is not None else "N/A",
                "subtitle": "Years across slice",
                "accent": "navy",
            },
        ]
    )

    st.markdown("---")
    st.caption(
        "Documented Age Group Boundaries: **Under 18** (< 18), **18–25** (18 to 25), "
        "**26–35** (26 to 35), **36–45** (36 to 45), **Above 45** (> 45)."
    )

    row1_col1, row1_col2 = st.columns(2)
    with row1_col1:
        gender_counts = (
            filtered["Gender"].fillna("Unknown").value_counts().reset_index()
            if not filtered.empty
            else pd.DataFrame(columns=["Gender", "Count"])
        )
        gender_counts.columns = ["Gender", "Count"]
        st.plotly_chart(
            plot_pie_or_donut(gender_counts, "Gender", "Count", "Gender Distribution (Donut)", hole=0.48),
            use_container_width=True,
        )
    with row1_col2:
        st.plotly_chart(
            plot_histogram(filtered, "AgeNum", "User Age Distribution", nbins=20, color_col="Gender", x_label="Age (Years)"),
            use_container_width=True,
        )

    row2_col1, row2_col2 = st.columns(2)
    with row2_col1:
        age_grp_df = summarize_user_age_groups(filtered)
        st.plotly_chart(
            plot_distribution_bar(
                age_grp_df,
                "AgeGroup",
                "UserCount",
                "Age Group Comparison",
                x_label="Age Group",
                y_label="Users",
            ),
            use_container_width=True,
        )
    with row2_col2:
        st.plotly_chart(
            plot_box(filtered, "Gender", "AgeNum", "Gender-wise Age Comparison", x_label="Gender", y_label="Age (Years)"),
            use_container_width=True,
        )

    row3_col1, row3_col2 = st.columns([1.3, 1])
    with row3_col1:
        domain_df = summarize_email_domains(filtered, top_n=12)
        st.plotly_chart(
            plot_distribution_bar(
                domain_df,
                "Domain",
                "UserCount",
                "Top Email Domains & Validation Summary",
                x_label="Email Domain",
                y_label="Users",
            ),
            use_container_width=True,
        )
    with row3_col2:
        st.subheader("Demographic Breakdown Table")
        demo_df = analyze_user_demographics(filtered)
        st.dataframe(demo_df, use_container_width=True, hide_index=True, height=340)

    st.subheader("User Directory (Usernames & Emails Masked for Privacy)")
    s_col, sort_col = st.columns([2, 1])
    search_q = s_col.text_input("Search users (ID, Masked UserName, Gender, Masked Email)", key="user_dir_search")
    sort_by = sort_col.selectbox("Sort by", options=["UserID", "MaskedUserName", "Age", "Gender"], key="user_dir_sort")

    directory = build_masked_user_directory(filtered)
    if search_q:
        q = search_q.strip().lower()
        mask = directory.apply(lambda col: col.astype(str).str.lower().str.contains(q, regex=False)).any(axis=1)
        directory = directory[mask]
    if sort_by in directory.columns:
        directory = directory.sort_values(sort_by)

    st.dataframe(directory, use_container_width=True, hide_index=True)

    st.download_button(
        "Download Masked Filtered Users (CSV)",
        data=dataframe_to_csv_bytes(directory),
        file_name="edupro_filtered_users_masked.csv",
        mime="text/csv",
    )


if __name__ == "__main__":
    st.set_page_config(page_title="User Analytics | EduPro Analytics", layout="wide")
    inject_custom_css()
    render_sidebar_controls()
    render_page()
