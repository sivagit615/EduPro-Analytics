"""
Shared Streamlit UI components, styling, session-state management, and
sidebar controls for the EduPro Analytics Dashboard.
"""

from pathlib import Path
from typing import Any
import pandas as pd
import streamlit as st

from analysis import generate_summary_report_markdown
from config import (
    APP_SUBTITLE,
    APP_TITLE,
    COMPLETE_DATASET_PATH,
    DATA_SOURCE_MODES,
    DATA_TEMPLATE_PATH,
    DEFAULT_VALIDATION_CONFIG,
    LOGO_PATH,
    SHEET_NAMES,
    SYNTHETIC_DEMO_PATH,
    THEME_COLORS,
    ValidationConfig,
)
from data_entry import create_complete_data_template
from data_loader import (
    create_synthetic_demo_workbook,
    find_primary_original_dataset,
    load_dataset_by_source,
    load_uploaded_dataset,
    save_synthetic_csv_datasets,
    save_workbook_sheets,
)
from data_validation import validate_workbook
from kpi_calculations import (
    calculate_course_kpis,
    calculate_documented_kpis,
    calculate_instructor_kpis,
    calculate_transaction_kpis,
    calculate_user_kpis,
)
from utils import mask_users_dataframe, workbooks_to_excel_bytes


def inject_custom_css() -> None:
    """Inject enterprise Navy, Royal Blue, Deep Teal, and Slate styling with high contrast."""
    st.markdown(
        f"""
        <style>
        :root {{
            --edupro-sidebar: {THEME_COLORS["sidebar"]};
            --edupro-navy: {THEME_COLORS["navy"]};
            --edupro-navy-mid: {THEME_COLORS["navy_mid"]};
            --edupro-navy-light: {THEME_COLORS["navy_light"]};
            --edupro-primary: {THEME_COLORS["primary"]};
            --edupro-teal: {THEME_COLORS["teal"]};
            --edupro-teal-light: {THEME_COLORS["teal_light"]};
            --edupro-selected: {THEME_COLORS["selected_bg"]};
            --edupro-bg: {THEME_COLORS["bg"]};
            --edupro-card: {THEME_COLORS["card"]};
            --edupro-border: {THEME_COLORS["border"]};
            --edupro-text: {THEME_COLORS["text"]};
            --edupro-muted: {THEME_COLORS["muted"]};
            --edupro-success: {THEME_COLORS["success"]};
            --edupro-warning: {THEME_COLORS["warning"]};
            --edupro-danger: {THEME_COLORS["danger"]};
            --edupro-space-sm: 0.5rem;
            --edupro-space-md: 1rem;
            --edupro-space-lg: 1.5rem;
            --edupro-radius: 12px;
        }}

        /* Reset accidental opacity/transparency across app containers */
        .stApp,
        section[data-testid="stMain"],
        [data-testid="stMainBlockContainer"],
        .element-container,
        [data-testid="stVerticalBlock"] {{
            opacity: 1 !important;
            filter: none !important;
        }}

        /* Global Typography & Streamlit 1.64 Main Container */
        .stApp {{
            background-color: var(--edupro-bg) !important;
            color: var(--edupro-text) !important;
            font-family: 'Inter', 'Segoe UI', Roboto, -apple-system, sans-serif;
        }}
        [data-testid="stMainBlockContainer"],
        .stApp .block-container {{
            padding: 1.75rem 2.25rem 2.5rem 2.25rem !important;
            max-width: 1480px !important;
        }}
        .stApp p, .stApp li, .stApp label {{
            font-size: 0.95rem;
            line-height: 1.55;
            color: var(--edupro-text);
            opacity: 1 !important;
        }}
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {{
            color: #475569 !important;
            font-size: 0.87rem !important;
            font-weight: 500 !important;
            line-height: 1.45 !important;
            opacity: 1 !important;
        }}
        div[data-testid="stHeadingWithActionElements"] {{
            padding-left: 0 !important;
            margin-left: 0 !important;
        }}
        .stApp h2 {{
            font-size: 1.35rem !important;
            font-weight: 700 !important;
            line-height: 1.35 !important;
            color: var(--edupro-navy) !important;
            margin: 1.25rem 0 0.5rem 0 !important;
            padding: 0 !important;
            text-align: left !important;
            opacity: 1 !important;
        }}
        .stApp h3 {{
            font-size: 1.08rem !important;
            font-weight: 700 !important;
            line-height: 1.4 !important;
            color: var(--edupro-navy) !important;
            margin: 0.95rem 0 0.35rem 0 !important;
            padding: 0 !important;
            text-align: left !important;
            opacity: 1 !important;
        }}
        .stApp hr {{
            margin: 1.15rem 0 !important;
            border: none;
            border-top: 1px solid var(--edupro-border);
        }}

        /* Main Area Inputs, Selectboxes, Sliders, Tabs, Buttons, and Tables */
        section[data-testid="stMain"] label,
        section[data-testid="stMain"] label p,
        section[data-testid="stMain"] [data-testid="stCheckbox"] label p {{
            color: var(--edupro-navy) !important;
            font-weight: 600 !important;
            font-size: 0.88rem !important;
            opacity: 1 !important;
        }}
        section[data-testid="stMain"] [data-testid="stThumbValue"],
        section[data-testid="stMain"] [data-testid="stSliderTickBarMin"],
        section[data-testid="stMain"] [data-testid="stSliderTickBarMax"] {{
            color: var(--edupro-navy) !important;
            font-weight: 600 !important;
            opacity: 1 !important;
        }}
        section[data-testid="stMain"] div[data-baseweb="select"] > div,
        section[data-testid="stMain"] div[data-baseweb="input"] > div,
        section[data-testid="stMain"] div[data-baseweb="base-input"] {{
            background-color: var(--edupro-card) !important;
            border: 1px solid var(--edupro-border) !important;
            color: var(--edupro-text) !important;
        }}
        section[data-testid="stMain"] input,
        section[data-testid="stMain"] textarea {{
            color: var(--edupro-text) !important;
            background-color: var(--edupro-card) !important;
        }}
        section[data-testid="stMain"] span[data-baseweb="tag"] {{
            background-color: var(--edupro-selected) !important;
            color: var(--edupro-navy) !important;
            border: 1px solid #93C5FD !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stMain"] span[data-baseweb="tag"] span {{
            color: var(--edupro-navy) !important;
        }}
        div[data-baseweb="popover"] ul[data-baseweb="menu"] {{
            background-color: var(--edupro-card) !important;
            border: 1px solid var(--edupro-border) !important;
        }}
        div[data-baseweb="popover"] ul[data-baseweb="menu"] li {{
            color: var(--edupro-text) !important;
        }}
        div[data-baseweb="popover"] ul[data-baseweb="menu"] li:hover,
        div[data-baseweb="popover"] ul[data-baseweb="menu"] li[aria-selected="true"] {{
            background-color: var(--edupro-selected) !important;
            color: var(--edupro-navy) !important;
        }}

        /* Main Buttons */
        section[data-testid="stMain"] .stButton > button,
        section[data-testid="stMain"] .stFormSubmitButton > button,
        section[data-testid="stMain"] button[data-testid="stBaseButton-secondary"],
        section[data-testid="stMain"] button[data-testid="stBaseButton-secondaryFormSubmit"] {{
            background-color: var(--edupro-card);
            color: var(--edupro-navy);
            border: 1px solid var(--edupro-border);
            border-radius: 8px;
            font-weight: 600;
            opacity: 1 !important;
        }}
        section[data-testid="stMain"] .stButton > button:hover,
        section[data-testid="stMain"] .stFormSubmitButton > button:hover,
        section[data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
        section[data-testid="stMain"] button[data-testid="stBaseButton-secondaryFormSubmit"]:hover {{
            background-color: var(--edupro-selected);
            border-color: var(--edupro-primary);
            color: var(--edupro-navy);
        }}
        section[data-testid="stMain"] .stButton > button[kind="primary"],
        section[data-testid="stMain"] .stFormSubmitButton > button[kind="primary"],
        section[data-testid="stMain"] button[data-testid="stBaseButton-primary"],
        section[data-testid="stMain"] button[data-testid="stBaseButton-primaryFormSubmit"],
        section[data-testid="stMain"] .stDownloadButton > button {{
            background-color: var(--edupro-primary) !important;
            color: #FFFFFF !important;
            border: 1px solid var(--edupro-primary) !important;
            border-radius: 8px;
            font-weight: 600;
            opacity: 1 !important;
        }}
        section[data-testid="stMain"] .stButton > button[kind="primary"] *,
        section[data-testid="stMain"] .stFormSubmitButton > button[kind="primary"] *,
        section[data-testid="stMain"] button[data-testid="stBaseButton-primary"] *,
        section[data-testid="stMain"] button[data-testid="stBaseButton-primaryFormSubmit"] *,
        section[data-testid="stMain"] .stDownloadButton > button * {{
            color: #FFFFFF !important;
        }}
        section[data-testid="stMain"] .stButton > button[kind="primary"]:hover,
        section[data-testid="stMain"] .stFormSubmitButton > button[kind="primary"]:hover,
        section[data-testid="stMain"] button[data-testid="stBaseButton-primary"]:hover,
        section[data-testid="stMain"] button[data-testid="stBaseButton-primaryFormSubmit"]:hover,
        section[data-testid="stMain"] .stDownloadButton > button:hover {{
            background-color: #1D4ED8 !important;
            border-color: #1D4ED8 !important;
        }}

        /* Tabs */
        button[data-baseweb="tab"] {{
            color: var(--edupro-text) !important;
            font-weight: 600 !important;
            opacity: 1 !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: var(--edupro-primary) !important;
            border-bottom-color: var(--edupro-primary) !important;
        }}
        button[data-baseweb="tab"]:hover {{
            background-color: var(--edupro-selected) !important;
            color: var(--edupro-navy) !important;
        }}

        /* Dataframes & Metrics */
        [data-testid="stDataFrame"] {{
            background-color: var(--edupro-card) !important;
            border: 1px solid var(--edupro-border) !important;
            border-radius: 10px;
            overflow: hidden;
        }}
        [data-testid="stMetric"] {{
            background-color: var(--edupro-card);
            border: 1px solid var(--edupro-border);
            border-radius: 10px;
            padding: 0.75rem 1rem;
        }}
        [data-testid="stMetricLabel"] p {{
            color: var(--edupro-navy) !important;
            font-weight: 600 !important;
            opacity: 1 !important;
        }}
        [data-testid="stMetricValue"] {{
            color: var(--edupro-navy) !important;
            font-weight: 700 !important;
            opacity: 1 !important;
        }}

        /* Semantic Alerts */
        div[data-testid="stAlert"] {{
            border-radius: 10px;
            margin-bottom: var(--edupro-space-md);
            opacity: 1 !important;
        }}
        div[data-testid="stAlert"] p,
        section[data-testid="stSidebar"] div[data-testid="stAlert"] p {{
            color: var(--edupro-text) !important;
            opacity: 1 !important;
        }}

        /* Sidebar Navigation & Controls (No wildcard color leak!) */
        section[data-testid="stSidebar"] {{
            background-color: var(--edupro-sidebar) !important;
            color: #FFFFFF;
        }}
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] h4,
        section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p,
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
            color: #F8FAFC !important;
            opacity: 1 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavItems"] {{
            padding-top: 0.5rem;
            padding-bottom: 0.5rem;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] {{
            display: flex;
            align-items: center;
            gap: 0.55rem;
            padding: 0.5rem 0.75rem;
            margin-bottom: 0.2rem;
            border-radius: 8px;
            line-height: 1.3;
            color: #FFFFFF !important;
            opacity: 1 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] span,
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] svg {{
            color: #F8FAFC !important;
            fill: currentColor;
            opacity: 1 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"] span {{
            white-space: normal;
            overflow-wrap: break-word;
            font-size: 0.92rem;
            font-weight: 500;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"]:hover {{
            background-color: rgba(37, 99, 235, 0.28) !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] {{
            background-color: var(--edupro-primary) !important;
            font-weight: 700 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] span {{
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }}
        section[data-testid="stSidebar"] hr {{
            border-top: 1px solid rgba(255, 255, 255, 0.2) !important;
            margin: 0.85rem 0 !important;
        }}
        section[data-testid="stSidebar"] .stSelectbox label,
        section[data-testid="stSidebar"] .stSelectbox label p,
        section[data-testid="stSidebar"] .stRadio label,
        section[data-testid="stSidebar"] .stRadio label p,
        section[data-testid="stSidebar"] .stFileUploader label,
        section[data-testid="stSidebar"] .stFileUploader label p,
        section[data-testid="stSidebar"] .stCheckbox label,
        section[data-testid="stSidebar"] .stCheckbox label p {{
            color: #F8FAFC !important;
            font-weight: 500 !important;
            line-height: 1.4 !important;
            opacity: 1 !important;
        }}
        /* Teal highlight for selected dataset radio item */
        section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
            background-color: var(--edupro-teal) !important;
            border-radius: 8px;
            padding: 0.35rem 0.55rem !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
            background-color: var(--edupro-navy-mid) !important;
            border: 1px solid #3B5984 !important;
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] span,
        section[data-testid="stSidebar"] div[data-baseweb="select"] svg {{
            color: #FFFFFF !important;
        }}
        /* Sidebar File Uploader visibility */
        section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {{
            background-color: var(--edupro-navy-mid) !important;
            border: 1px dashed #60A5FA !important;
            border-radius: 8px;
            color: #F8FAFC !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
        section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small {{
            color: #E2E8F0 !important;
            opacity: 1 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {{
            background-color: var(--edupro-primary) !important;
            color: #FFFFFF !important;
            border: none !important;
            font-weight: 600 !important;
        }}
        section[data-testid="stSidebar"] .stButton > button,
        section[data-testid="stSidebar"] .stDownloadButton > button {{
            background-color: var(--edupro-teal) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 8px;
            font-weight: 600 !important;
            opacity: 1 !important;
        }}
        section[data-testid="stSidebar"] .stButton > button *,
        section[data-testid="stSidebar"] .stDownloadButton > button * {{
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] .stButton > button:hover,
        section[data-testid="stSidebar"] .stDownloadButton > button:hover {{
            background-color: var(--edupro-teal-light) !important;
            color: #FFFFFF !important;
        }}

        /* Hero Page Header */
        .edupro-header {{
            background: linear-gradient(135deg, var(--edupro-navy) 0%, var(--edupro-navy-mid) 65%, var(--edupro-teal) 100%);
            padding: 1.5rem 1.75rem;
            border-radius: 14px;
            color: #FFFFFF;
            margin: 0 0 var(--edupro-space-md) 0;
            text-align: left;
            box-shadow: 0 4px 14px rgba(20, 43, 74, 0.14);
        }}
        .edupro-header h1 {{
            margin: 0;
            font-size: 1.85rem;
            font-weight: 700;
            line-height: 1.25;
            letter-spacing: -0.01em;
            color: #FFFFFF !important;
            text-align: left;
        }}
        .edupro-header p {{
            margin: 0.4rem 0 0 0;
            font-size: 0.96rem;
            line-height: 1.45;
            color: #F1F5F9 !important;
            text-align: left;
        }}
        .edupro-badge {{
            display: inline-block;
            background-color: var(--edupro-teal);
            border: 1px solid #5EEAD4;
            color: #FFFFFF !important;
            padding: 0.24rem 0.75rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            line-height: 1.25;
            margin-top: 0.65rem;
        }}

        /* Responsive Equal-Height KPI Grid & Cards */
        .kpi-grid {{
            display: grid;
            gap: 0.95rem;
            width: 100%;
            align-items: stretch;
            margin: 0.25rem 0 0.6rem 0;
        }}
        .kpi-grid.cols-6 {{ grid-template-columns: repeat(6, minmax(0, 1fr)); }}
        .kpi-grid.cols-5 {{ grid-template-columns: repeat(5, minmax(0, 1fr)); }}
        .kpi-grid.cols-4 {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
        .kpi-grid.cols-3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}

        @media (max-width: 1380px) {{
            .kpi-grid.cols-6,
            .kpi-grid.cols-5 {{
                grid-template-columns: repeat(3, minmax(0, 1fr));
            }}
        }}
        @media (max-width: 900px) {{
            [data-testid="stMainBlockContainer"],
            .stApp .block-container {{
                padding: 1.25rem 1.25rem 2rem 1.25rem !important;
            }}
            .kpi-grid.cols-6,
            .kpi-grid.cols-5,
            .kpi-grid.cols-4,
            .kpi-grid.cols-3 {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        @media (max-width: 560px) {{
            .kpi-grid.cols-6,
            .kpi-grid.cols-5,
            .kpi-grid.cols-4,
            .kpi-grid.cols-3 {{
                grid-template-columns: 1fr;
            }}
        }}

        .kpi-card {{
            background-color: var(--edupro-card);
            border: 1px solid var(--edupro-border);
            border-top: 4px solid var(--edupro-teal);
            border-radius: var(--edupro-radius);
            padding: 1rem 1.1rem;
            box-shadow: 0 2px 6px rgba(20, 43, 74, 0.06);
            display: flex;
            flex-direction: column;
            min-height: 154px;
            height: 100%;
            box-sizing: border-box;
        }}
        .kpi-card.blue {{
            border-top-color: var(--edupro-primary);
        }}
        .kpi-label {{
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            line-height: 1.3;
            color: var(--edupro-navy) !important;
            min-height: 2.65rem;
            display: flex;
            align-items: flex-start;
            margin-bottom: 0.35rem;
            overflow-wrap: break-word;
        }}
        .kpi-value {{
            font-size: clamp(1.3rem, 1.65vw, 1.7rem);
            font-weight: 800;
            color: var(--edupro-navy) !important;
            line-height: 1.2;
            min-height: 2.2rem;
            display: flex;
            align-items: center;
            overflow-wrap: break-word;
            word-break: break-word;
        }}
        .kpi-sub {{
            font-size: 0.82rem;
            font-weight: 500;
            line-height: 1.35;
            color: #475569 !important;
            margin-top: auto;
            padding-top: 0.45rem;
            min-height: 2.1rem;
            display: flex;
            align-items: flex-end;
            overflow-wrap: break-word;
        }}

        /* Expanders & Information Panels */
        div[data-testid="stExpander"],
        div[data-testid="stExpander"] details {{
            background-color: var(--edupro-card) !important;
            border: 1px solid var(--edupro-border) !important;
            border-radius: 10px;
            margin-bottom: 0.65rem;
            overflow: hidden;
            box-shadow: 0 1px 3px rgba(20, 43, 74, 0.04);
        }}
        div[data-testid="stExpander"] summary {{
            min-height: 2.75rem;
            padding: 0.65rem 1rem;
            display: flex;
            align-items: center;
            background-color: var(--edupro-card) !important;
            color: var(--edupro-navy) !important;
        }}
        div[data-testid="stExpander"] summary:hover {{
            background-color: var(--edupro-selected) !important;
        }}
        div[data-testid="stExpander"] summary p {{
            margin: 0 !important;
            font-size: 0.94rem !important;
            font-weight: 600 !important;
            color: var(--edupro-navy) !important;
            line-height: 1.35 !important;
            white-space: normal !important;
            opacity: 1 !important;
        }}
        div[data-testid="stExpander"] summary svg {{
            color: var(--edupro-navy) !important;
            fill: currentColor;
        }}
        div[data-testid="stExpanderDetails"] {{
            padding: 0.5rem 1rem 0.9rem 1rem;
            background-color: var(--edupro-card) !important;
            border-top: 1px solid var(--edupro-border);
        }}
        div[data-testid="stExpanderDetails"] p {{
            color: var(--edupro-text) !important;
            opacity: 1 !important;
        }}
        div[data-testid="stExpanderDetails"] code {{
            white-space: pre-wrap;
            word-break: break-word;
            background-color: var(--edupro-bg);
            color: var(--edupro-navy);
            padding: 0.15rem 0.35rem;
            border-radius: 4px;
            border: 1px solid var(--edupro-border);
        }}
        .section-card {{
            background-color: var(--edupro-card);
            border: 1px solid var(--edupro-border);
            border-radius: var(--edupro-radius);
            padding: 1.1rem 1.25rem;
            margin-bottom: var(--edupro-space-md);
        }}

        /* Compact Lavender/Violet Demo Data Notice Banner */
        .demo-notice-banner {{
            display: flex;
            align-items: center;
            gap: 0.65rem;
            background-color: #EDE9FE;
            border: 1px solid #C4B5FD;
            border-left: 4px solid #6D28D9;
            border-radius: 10px;
            padding: 0.65rem 1rem;
            margin: 0 0 0.95rem 0;
            color: #2E1065;
        }}
        .demo-notice-icon {{
            flex-shrink: 0;
            width: 18px;
            height: 18px;
            color: #5B21B6;
            display: flex;
            align-items: center;
            justify-content: center;
        }}
        .demo-notice-text {{
            font-size: 0.89rem;
            font-weight: 500;
            line-height: 1.4;
            color: #2E1065 !important;
            margin: 0;
        }}
        .demo-notice-text strong {{
            color: #3B0764 !important;
            font-weight: 700;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    """Initialize session state with real project dataset and configuration."""
    if "validation_config" not in st.session_state:
        st.session_state["validation_config"] = ValidationConfig(
            rating_min=DEFAULT_VALIDATION_CONFIG.rating_min,
            rating_max=DEFAULT_VALIDATION_CONFIG.rating_max,
            age_min=DEFAULT_VALIDATION_CONFIG.age_min,
            age_max=DEFAULT_VALIDATION_CONFIG.age_max,
            experience_min=DEFAULT_VALIDATION_CONFIG.experience_min,
            experience_max=DEFAULT_VALIDATION_CONFIG.experience_max,
        )
    if "data_mode" not in st.session_state:
        has_original = find_primary_original_dataset() is not None
        st.session_state["data_mode"] = DATA_SOURCE_MODES[2] if has_original else DATA_SOURCE_MODES[1]
    if "transactions_are_enrollments" not in st.session_state:
        st.session_state["transactions_are_enrollments"] = False
    if "data_version" not in st.session_state:
        st.session_state["data_version"] = 0
    if "sheets" not in st.session_state or "dataset_meta" not in st.session_state:
        sheets, meta = load_dataset_by_source(st.session_state["data_mode"])
        st.session_state["sheets"] = sheets
        st.session_state["dataset_meta"] = meta
    if not SYNTHETIC_DEMO_PATH.exists():
        create_synthetic_demo_workbook(SYNTHETIC_DEMO_PATH)
    if not DATA_TEMPLATE_PATH.exists():
        create_complete_data_template()


def sanitize_sheets_for_public_export(sheets: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Return a copy of sheets with personal UserName and Email fields masked for safe export."""
    sanitized = {k: v.copy() for k, v in sheets.items()}
    if "Users" in sanitized:
        sanitized["Users"] = mask_users_dataframe(sanitized["Users"])
    return sanitized


def is_synthetic_mode() -> bool:
    """Return True when synthetic instructor, course, and transaction CSVs are active."""
    return st.session_state.get("data_mode") in (DATA_SOURCE_MODES[1], DATA_SOURCE_MODES[2])


def render_synthetic_banner(context_label: str = "") -> None:
    """Render a compact lavender/violet information banner disclosing synthetic demo data."""
    _ = context_label
    if is_synthetic_mode():
        info_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" '
            'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            '<circle cx="12" cy="12" r="10"></circle>'
            '<line x1="12" y1="16" x2="12" y2="12"></line>'
            '<line x1="12" y1="8" x2="12.01" y2="8"></line>'
            "</svg>"
        )
        st.markdown(
            f"""
            <div class="demo-notice-banner" role="status">
                <span class="demo-notice-icon">{info_svg}</span>
                <p class="demo-notice-text">
                    <strong>DEMO DATA NOTICE</strong> — Instructor, course and transaction analytics use synthetic demonstration data. Results do not represent actual EduPro platform performance.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _bump_data_version() -> None:
    """Increment data version to invalidate cached export payloads."""
    st.session_state["data_version"] = int(st.session_state.get("data_version", 0)) + 1


def get_active_sheets() -> dict[str, pd.DataFrame]:
    """Return the currently active sheets dictionary from session state."""
    init_session_state()
    return st.session_state["sheets"]


def get_validation_config() -> ValidationConfig:
    """Return active configurable ValidationConfig."""
    init_session_state()
    return st.session_state["validation_config"]


def set_active_sheets(updated_sheets: dict[str, pd.DataFrame], persist_real: bool = True) -> None:
    """Update active sheets in session state and persist edits without modifying original files."""
    st.session_state["sheets"] = updated_sheets
    _bump_data_version()
    if not persist_real:
        return
    mode = st.session_state.get("data_mode", DATA_SOURCE_MODES[2])
    if mode == DATA_SOURCE_MODES[0]:
        save_workbook_sheets(updated_sheets, COMPLETE_DATASET_PATH)
    elif mode == DATA_SOURCE_MODES[1]:
        save_synthetic_csv_datasets(updated_sheets)
    elif mode == DATA_SOURCE_MODES[2]:
        save_synthetic_csv_datasets(updated_sheets)
        save_workbook_sheets(updated_sheets, COMPLETE_DATASET_PATH)
    if "dataset_meta" in st.session_state:
        st.session_state["dataset_meta"]["working_counts"] = {k: len(v) for k, v in updated_sheets.items()}


def render_page_header(title: str, subtitle: str, badge_text: str | None = None) -> None:
    """Render a clean Navy/Teal banner header."""
    mode = st.session_state.get("data_mode", DATA_SOURCE_MODES[2])
    badge = badge_text or f"Dataset Source: {mode}"
    st.markdown(
        f"""
        <div class="edupro-header">
            <h1>{title}</h1>
            <p>{subtitle}</p>
            <span class="edupro-badge">{badge}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _kpi_card_html(label: str, value: str, subtitle: str = "", accent: str = "teal") -> str:
    """Build reusable HTML markup for a single aligned KPI card."""
    accent_cls = "blue" if accent in ("navy", "blue") else ""
    safe_sub = subtitle or "&nbsp;"
    return (
        f'<div class="kpi-card {accent_cls}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value" title="{value}">{value}</div>'
        f'<div class="kpi-sub">{safe_sub}</div>'
        f"</div>"
    )


def render_kpi_card(label: str, value: str, subtitle: str = "", accent: str = "teal") -> None:
    """Render a modern styled KPI card."""
    st.markdown(_kpi_card_html(label, value, subtitle, accent), unsafe_allow_html=True)


def render_kpi_grid(cards: list[dict[str, str]]) -> None:
    """
    Render a responsive, equal-height grid of KPI cards so titles, values,
    and subtitles align identically across Desktop, Laptop, and Tablet widths.
    """
    if not cards:
        return
    col_count = min(max(len(cards), 3), 6)
    cards_html = "".join(
        _kpi_card_html(
            label=c["label"],
            value=c["value"],
            subtitle=c.get("subtitle", ""),
            accent=c.get("accent", "teal"),
        )
        for c in cards
    )
    st.markdown(f'<div class="kpi-grid cols-{col_count}">{cards_html}</div>', unsafe_allow_html=True)


def render_sidebar_controls() -> None:
    """Render branding, dataset mode switcher, file upload section, and quick exports."""
    init_session_state()
    with st.sidebar:
        if LOGO_PATH.exists():
            st.image(str(LOGO_PATH), width=110)
        st.markdown(f"### {APP_TITLE}")
        st.caption(APP_SUBTITLE)
        st.divider()

        st.markdown("#### Dataset Source Selector")
        current_mode = st.session_state.get("data_mode", DATA_SOURCE_MODES[2])
        mode_idx = DATA_SOURCE_MODES.index(current_mode) if current_mode in DATA_SOURCE_MODES else 2
        mode_choice = st.radio(
            "Select active data source",
            options=list(DATA_SOURCE_MODES),
            index=mode_idx,
            help=(
                "Original Users Dataset loads only real Users. Synthetic Instructor and Course Dataset loads "
                "data/synthetic/*.csv. Combined Demo View displays both in separated tables without merging entities."
            ),
        )
        if mode_choice != st.session_state["data_mode"]:
            st.session_state["data_mode"] = mode_choice
            sheets, meta = load_dataset_by_source(mode_choice)
            st.session_state["sheets"] = sheets
            st.session_state["dataset_meta"] = meta
            _bump_data_version()
            st.rerun()

        st.divider()
        st.markdown("#### Data Upload")
        uploaded = st.file_uploader(
            "Upload CSV or Excel (.xlsx)",
            type=["csv", "xlsx", "xls"],
            key="sidebar_uploader",
        )
        upload_target = st.selectbox(
            "Target sheet (for CSV / single-sheet upload)",
            options=list(SHEET_NAMES),
            key="sidebar_upload_target",
        )
        if uploaded is not None and st.button("Load Uploaded Data", use_container_width=True):
            try:
                loaded_sheets = load_uploaded_dataset(uploaded, target_sheet=upload_target)
                st.session_state["sheets"] = loaded_sheets
                _bump_data_version()
                save_workbook_sheets(loaded_sheets, COMPLETE_DATASET_PATH)
                st.success(f"Loaded '{uploaded.name}' successfully.")
                st.rerun()
            except Exception as exc:
                st.error(f"Upload failed: {exc}")

        if st.button("Reload Active Source", use_container_width=True):
            sheets, meta = load_dataset_by_source(st.session_state["data_mode"])
            st.session_state["sheets"] = sheets
            st.session_state["dataset_meta"] = meta
            _bump_data_version()
            st.success(f"Reloaded '{st.session_state['data_mode']}' from disk.")
            st.rerun()

        st.divider()
        st.markdown("#### Business Definitions")
        st.session_state["transactions_are_enrollments"] = st.checkbox(
            "Confirm 1 Transaction = 1 Enrollment",
            value=st.session_state["transactions_are_enrollments"],
            help="Unchecked by default. Enable only when confirmed by business rules so Enrollment Influence Ratio and enrollment phrasing unlock.",
        )

        st.divider()
        st.markdown("#### Quick Exports")
        active_sheets = get_active_sheets()
        cfg = get_validation_config()
        enroll_flag = bool(st.session_state.get("transactions_are_enrollments", False))

        def _build_excel_export() -> bytes:
            return workbooks_to_excel_bytes(sanitize_sheets_for_public_export(active_sheets))

        def _build_summary_md_export() -> bytes:
            u_kpis = calculate_user_kpis(active_sheets["Users"])
            t_kpis = calculate_instructor_kpis(active_sheets["Teachers"], active_sheets["Courses"], active_sheets["Transactions"])
            c_kpis = calculate_course_kpis(active_sheets["Courses"], active_sheets["Transactions"])
            tx_kpis = calculate_transaction_kpis(active_sheets["Transactions"])
            doc_kpis = calculate_documented_kpis(
                active_sheets["Teachers"],
                active_sheets["Courses"],
                active_sheets["Transactions"],
                config=cfg,
                transactions_represent_enrollments=enroll_flag,
            )
            qual = validate_workbook(active_sheets, config=cfg)
            return generate_summary_report_markdown(
                active_sheets, u_kpis, t_kpis, c_kpis, tx_kpis, doc_kpis, qual
            ).encode("utf-8")

        st.download_button(
            "Download Active Workbook (.xlsx)",
            data=_build_excel_export,
            file_name="EduPro_Original_Users.xlsx"
            if st.session_state["data_mode"] == DATA_SOURCE_MODES[0]
            else "EduPro_Synthetic_Demo_Workbook.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        st.download_button(
            "Download Summary Report (.md)",
            data=_build_summary_md_export,
            file_name="EduPro_Summary_Report.md",
            mime="text/markdown",
            use_container_width=True,
        )

