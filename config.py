"""
Configuration module for the EduPro Analytics application.

Defines centralized filesystem paths, application metadata, dataset schemas,
configurable validation bounds, age-group boundaries, and UI theme constants.
"""

from dataclasses import dataclass
from pathlib import Path

BASE_DIR: Path = Path(__file__).resolve().parent

DATA_DIR: Path = BASE_DIR / "data"
ORIGINAL_DATA_DIR: Path = DATA_DIR / "original"
SYNTHETIC_DIR: Path = DATA_DIR / "synthetic"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
TEMPLATES_DATA_DIR: Path = DATA_DIR / "templates"

COMPLETE_DATASET_PATH: Path = PROCESSED_DATA_DIR / "EduPro_Complete_Dataset.xlsx"
SYNTHETIC_DEMO_PATH: Path = PROCESSED_DATA_DIR / "EduPro_Synthetic_Demo_Data.xlsx"
SYNTHETIC_TEACHERS_CSV: Path = SYNTHETIC_DIR / "teachers_synthetic.csv"
SYNTHETIC_COURSES_CSV: Path = SYNTHETIC_DIR / "courses_synthetic.csv"
SYNTHETIC_TRANSACTIONS_CSV: Path = SYNTHETIC_DIR / "transactions_synthetic.csv"
DATA_TEMPLATE_PATH: Path = TEMPLATES_DATA_DIR / "EduPro_Data_Template.xlsx"

DATA_SOURCE_MODES: tuple[str, ...] = (
    "Original Users Dataset",
    "Synthetic Instructor and Course Dataset",
    "Combined Demo View",
)

ASSETS_DIR: Path = BASE_DIR / "assets"
LOGO_PATH: Path = ASSETS_DIR / "logo.png"

APP_TITLE: str = "EduPro Analytics Dashboard"
APP_SUBTITLE: str = "Instructor Performance and Course Quality Evaluation"
SUPPORTED_EXTENSIONS: tuple[str, ...] = (".csv", ".xlsx", ".xls")

SHEET_NAMES: tuple[str, ...] = ("Users", "Teachers", "Courses", "Transactions")

SHEET_SCHEMAS: dict[str, list[str]] = {
    "Users": ["UserID", "UserName", "Age", "Gender", "Email"],
    "Teachers": [
        "TeacherID",
        "UserID",
        "TeacherName",
        "Age",
        "Gender",
        "Expertise",
        "YearsOfExperience",
        "TeacherRating",
    ],
    "Courses": [
        "CourseID",
        "CourseName",
        "CourseCategory",
        "CourseType",
        "CourseLevel",
        "CoursePrice",
        "CourseDuration",
        "CourseRating",
    ],
    "Transactions": [
        "TransactionID",
        "UserID",
        "CourseID",
        "TransactionDate",
        "Amount",
        "PaymentMethod",
        "TeacherID",
    ],
}

PRIMARY_KEYS: dict[str, str] = {
    "Users": "UserID",
    "Teachers": "TeacherID",
    "Courses": "CourseID",
    "Transactions": "TransactionID",
}

ID_PREFIXES: dict[str, str] = {
    "Users": "U",
    "Teachers": "TC",
    "Courses": "CR",
    "Transactions": "TT",
}

AGE_GROUP_LABELS: list[str] = [
    "Under 18",
    "18–25",
    "26–35",
    "36–45",
    "Above 45",
]

GENDER_OPTIONS: list[str] = ["Female", "Male", "Other", "Prefer not to say"]
COURSE_LEVEL_OPTIONS: list[str] = ["Beginner", "Intermediate", "Advanced"]
COURSE_TYPE_OPTIONS: list[str] = ["Free", "Paid"]
PAYMENT_METHOD_OPTIONS: list[str] = ["Credit Card", "PayPal", "Bank Transfer", "Other"]

THEME_COLORS: dict[str, str] = {
    "sidebar": "#142B4A",
    "navy": "#142B4A",
    "navy_mid": "#1E3A5F",
    "navy_light": "#2C4E7E",
    "primary": "#2563EB",
    "teal": "#0F766E",
    "teal_light": "#0D9488",
    "selected_bg": "#DBEAFE",
    "bg": "#F1F5F9",
    "card": "#FFFFFF",
    "border": "#CBD5E1",
    "text": "#1E293B",
    "muted": "#64748B",
    "success": "#15803D",
    "warning": "#B45309",
    "danger": "#B91C1C",
}

PLOTLY_PALETTE: list[str] = [
    "#2563EB",  # Royal Blue
    "#0F766E",  # Deep Teal
    "#7C3AED",  # Violet
    "#D97706",  # Amber
    "#0284C7",  # Sky Blue
    "#475569",  # Slate
    "#142B4A",  # Midnight Navy
    "#0D9488",  # Bright Teal
    "#4F46E5",  # Indigo
    "#B45309",  # Deep Amber
    "#0369A1",  # Deep Sky
    "#334155",  # Dark Slate
]


@dataclass
class ValidationConfig:
    """Configurable validation bounds for data quality and entry checks."""

    rating_min: float = 1.0
    rating_max: float = 5.0
    age_min: int = 10
    age_max: int = 100
    experience_min: int = 0
    experience_max: int = 70
    price_min: float = 0.0
    duration_min: float = 0.0


DEFAULT_VALIDATION_CONFIG = ValidationConfig()


def get_project_paths() -> dict[str, Path]:
    """Return a mapping of key project directory and asset paths."""
    return {
        "base": BASE_DIR,
        "data": DATA_DIR,
        "original_data": ORIGINAL_DATA_DIR,
        "processed_data": PROCESSED_DATA_DIR,
        "templates_data": TEMPLATES_DATA_DIR,
        "complete_dataset": COMPLETE_DATASET_PATH,
        "synthetic_demo": SYNTHETIC_DEMO_PATH,
        "data_template": DATA_TEMPLATE_PATH,
        "assets": ASSETS_DIR,
        "logo": LOGO_PATH,
    }
