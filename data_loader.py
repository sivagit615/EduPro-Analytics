"""
Read-only dataset discovery and loading utilities for EduPro Analytics.

Supports inspecting and reading CSV and Excel workbooks (via Pandas and
OpenPyXL) while preserving all original files untouched, and manages
initialization and persistence of the expanded EduPro_Complete_Dataset.xlsx.
"""

from io import BytesIO
from pathlib import Path
from typing import Any
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import pandas as pd

from config import (
    COMPLETE_DATASET_PATH,
    DATA_SOURCE_MODES,
    ORIGINAL_DATA_DIR,
    PROCESSED_DATA_DIR,
    SHEET_NAMES,
    SHEET_SCHEMAS,
    SUPPORTED_EXTENSIONS,
    SYNTHETIC_COURSES_CSV,
    SYNTHETIC_DEMO_PATH,
    SYNTHETIC_DIR,
    SYNTHETIC_TEACHERS_CSV,
    SYNTHETIC_TRANSACTIONS_CSV,
    THEME_COLORS,
)
from utils import ensure_directory_exists, list_dataset_files


def discover_datasets(directory: Path | None = None) -> list[Path]:
    """Discover available dataset files in the specified or default original data directory."""
    target_dir = directory or ORIGINAL_DATA_DIR
    return list_dataset_files(target_dir, extensions=SUPPORTED_EXTENSIONS)


def get_excel_sheet_names(file_path: Path) -> list[str]:
    """Return the list of worksheet names in an Excel workbook."""
    if not file_path.exists():
        raise FileNotFoundError(f"Workbook not found: {file_path}")
    workbook = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    try:
        return list(workbook.sheetnames)
    finally:
        workbook.close()


def load_dataset(file_path: Path, sheet_name: str | None = None) -> pd.DataFrame:
    """Load a CSV file or a specific Excel worksheet into a DataFrame."""
    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(file_path)
    if suffix in (".xlsx", ".xls"):
        target_sheet = sheet_name if sheet_name is not None else 0
        return pd.read_excel(file_path, sheet_name=target_sheet)
    raise ValueError(f"Unsupported file extension: {file_path.suffix}")


def load_workbook_sheets(file_path: Path) -> dict[str, pd.DataFrame]:
    """Load all worksheets from an Excel workbook into a dictionary of DataFrames."""
    if not file_path.exists():
        raise FileNotFoundError(f"Workbook not found: {file_path}")
    sheet_names = get_excel_sheet_names(file_path)
    sheets: dict[str, pd.DataFrame] = {}
    with pd.ExcelFile(file_path) as xls:
        for name in sheet_names:
            sheets[name] = pd.read_excel(xls, sheet_name=name)
    return sheets


def align_sheets_to_schema(raw_sheets: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """
    Ensure all four canonical sheets (Users, Teachers, Courses, Transactions) exist
    with required schema columns while preserving all original columns and records.
    Missing columns (such as Teachers.UserID) are added with null values without
    fabricating any data.
    """
    aligned: dict[str, pd.DataFrame] = {}
    for sheet in SHEET_NAMES:
        expected_cols = SHEET_SCHEMAS[sheet]
        if sheet in raw_sheets and raw_sheets[sheet] is not None:
            df = raw_sheets[sheet].copy()
        else:
            df = pd.DataFrame(columns=expected_cols)

        for col in expected_cols:
            if col not in df.columns:
                df[col] = pd.NA

        extra_cols = [c for c in df.columns if c not in expected_cols]
        ordered_cols = expected_cols + extra_cols
        df = df[ordered_cols]

        if sheet == "Transactions" and "TransactionDate" in df.columns and len(df) > 0:
            df["TransactionDate"] = pd.to_datetime(df["TransactionDate"], errors="coerce")

        aligned[sheet] = df
    return aligned


def save_workbook_sheets(sheets: dict[str, pd.DataFrame], output_path: Path) -> Path:
    """Persist a multi-sheet dictionary of DataFrames to an Excel workbook with styling."""
    ensure_directory_exists(output_path.parent)
    header_fill = PatternFill(
        start_color=THEME_COLORS["navy"].lstrip("#"),
        end_color=THEME_COLORS["navy"].lstrip("#"),
        fill_type="solid",
    )
    header_font = Font(color="FFFFFF", bold=True, size=11)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            export_df = df.copy()
            if "TransactionDate" in export_df.columns:
                dt_series = pd.to_datetime(export_df["TransactionDate"], errors="coerce")
                export_df["TransactionDate"] = dt_series.dt.strftime("%Y-%m-%d").where(
                    dt_series.notna(), export_df["TransactionDate"]
                )
            safe_name = sheet_name[:31]
            export_df.to_excel(writer, sheet_name=safe_name, index=False)
            ws = writer.sheets[safe_name]
            ws.freeze_panes = "A2"
            for col_idx, col_name in enumerate(export_df.columns, start=1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                sample_vals = (
                    export_df[col_name].dropna().astype(str).head(250).tolist()
                    if len(export_df) > 0
                    else []
                )
                max_len = max([len(str(col_name))] + [len(v) for v in sample_vals])
                ws.column_dimensions[cell.column_letter].width = min(max(max_len + 4, 14), 42)
    return output_path


def find_primary_original_dataset() -> Path | None:
    """Locate the primary original dataset in data/original/."""
    files = discover_datasets(ORIGINAL_DATA_DIR)
    if not files:
        return None
    for f in files:
        if "edupro" in f.stem.lower() and f.suffix.lower() in (".xlsx", ".xls"):
            return f
    return files[0]


def load_original_workbook() -> tuple[dict[str, pd.DataFrame], Path | None]:
    """
    Read the original dataset in read-only mode without modifying it.
    Returns (aligned_sheets, source_path). If no original file exists, returns
    empty schema-aligned sheets and None.
    """
    source_path = find_primary_original_dataset()
    if source_path is None:
        return align_sheets_to_schema({}), None

    if source_path.suffix.lower() == ".csv":
        df = load_dataset(source_path)
        raw_sheets = {"Users": df}
    else:
        raw_sheets = load_workbook_sheets(source_path)

    return align_sheets_to_schema(raw_sheets), source_path


def initialize_complete_dataset(force_refresh_from_original: bool = False) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """
    Load EduPro_Complete_Dataset.xlsx from data/processed/ if present, otherwise
    create it by importing all untouched records from data/original/.
    Returns (sheets_dict, provenance_metadata).
    """
    ensure_directory_exists(PROCESSED_DATA_DIR)
    if COMPLETE_DATASET_PATH.exists() and not force_refresh_from_original:
        processed_sheets = align_sheets_to_schema(load_workbook_sheets(COMPLETE_DATASET_PATH))
        original_path = find_primary_original_dataset()
        metadata = {
            "source_mode": "Real Project Dataset (EduPro_Complete_Dataset.xlsx)",
            "original_path": str(original_path) if original_path else None,
            "working_path": str(COMPLETE_DATASET_PATH),
            "working_counts": {k: len(v) for k, v in processed_sheets.items()},
        }
        return processed_sheets, metadata

    original_sheets, original_path = load_original_workbook()

    save_workbook_sheets(original_sheets, COMPLETE_DATASET_PATH)
    metadata = {
        "source_mode": "Real Project Dataset (Initialized from Original)",
        "original_path": str(original_path) if original_path else None,
        "working_path": str(COMPLETE_DATASET_PATH),
        "original_counts": {k: len(v) for k, v in original_sheets.items()},
        "working_counts": {k: len(v) for k, v in original_sheets.items()},
    }
    return original_sheets, metadata


def load_uploaded_dataset(uploaded_file: Any, target_sheet: str = "Users") -> dict[str, pd.DataFrame]:
    """
    Load an uploaded CSV or Excel file (Streamlit UploadedFile or file-like object
    with a .name attribute) into schema-aligned sheets.
    """
    filename = getattr(uploaded_file, "name", "uploaded.xlsx")
    suffix = Path(filename).suffix.lower()
    raw_bytes = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
    buffer = BytesIO(raw_bytes)

    if suffix == ".csv":
        df = pd.read_csv(buffer)
        return align_sheets_to_schema({target_sheet: df})
    if suffix in (".xlsx", ".xls"):
        with pd.ExcelFile(buffer) as xls:
            raw_sheets = {name: pd.read_excel(xls, sheet_name=name) for name in xls.sheet_names}
        if len(raw_sheets) == 1 and list(raw_sheets.keys())[0] not in SHEET_NAMES:
            only_df = next(iter(raw_sheets.values()))
            return align_sheets_to_schema({target_sheet: only_df})
        return align_sheets_to_schema(raw_sheets)
    raise ValueError(f"Unsupported upload format: {suffix}")


def create_synthetic_demo_workbook(output_path: Path | None = None) -> Path:
    """
    Create a strictly separated synthetic demo workbook (EduPro_Synthetic_Demo_Data.xlsx)
    containing clearly labeled synthetic sample rows for demonstration/testing only.
    Never mixed with real project data.
    """
    target = output_path or SYNTHETIC_DEMO_PATH
    demo_users = pd.DataFrame(
        [
            {"UserID": "DEMO_U01", "UserName": "demo_learner_1", "Age": 22, "Gender": "Female", "Email": "demo1@example.org"},
            {"UserID": "DEMO_U02", "UserName": "demo_learner_2", "Age": 29, "Gender": "Male", "Email": "demo2@example.org"},
            {"UserID": "DEMO_U03", "UserName": "demo_instructor_1", "Age": 38, "Gender": "Female", "Email": "demo_prof@example.org"},
            {"UserID": "DEMO_U04", "UserName": "demo_learner_3", "Age": 17, "Gender": "Male", "Email": "demo3@example.org"},
            {"UserID": "DEMO_U05", "UserName": "demo_learner_4", "Age": 47, "Gender": "Female", "Email": "demo4@example.org"},
        ]
    )
    demo_teachers = pd.DataFrame(
        [
            {"TeacherID": "DEMO_TC01", "UserID": "DEMO_U03", "TeacherName": "Demo Instructor A", "Age": 38, "Gender": "Female", "Expertise": "Data Science", "YearsOfExperience": 10, "TeacherRating": 4.6},
            {"TeacherID": "DEMO_TC02", "UserID": pd.NA, "TeacherName": "Demo Instructor B", "Age": 44, "Gender": "Male", "Expertise": "Cybersecurity", "YearsOfExperience": 14, "TeacherRating": 4.1},
            {"TeacherID": "DEMO_TC03", "UserID": pd.NA, "TeacherName": "Demo Instructor C", "Age": 31, "Gender": "Female", "Expertise": "Design", "YearsOfExperience": 5, "TeacherRating": 3.4},
        ]
    )
    demo_courses = pd.DataFrame(
        [
            {"CourseID": "DEMO_CR01", "CourseName": "Demo Intro to Python", "CourseCategory": "Data Science", "CourseType": "Free", "CourseLevel": "Beginner", "CoursePrice": 0.0, "CourseDuration": 12.0, "CourseRating": 4.7},
            {"CourseID": "DEMO_CR02", "CourseName": "Demo Network Defense", "CourseCategory": "Cybersecurity", "CourseType": "Paid", "CourseLevel": "Intermediate", "CoursePrice": 149.0, "CourseDuration": 24.5, "CourseRating": 4.2},
            {"CourseID": "DEMO_CR03", "CourseName": "Demo UI Prototyping", "CourseCategory": "Design", "CourseType": "Paid", "CourseLevel": "Advanced", "CoursePrice": 199.0, "CourseDuration": 18.0, "CourseRating": 3.6},
        ]
    )
    demo_transactions = pd.DataFrame(
        [
            {"TransactionID": "DEMO_TT01", "UserID": "DEMO_U01", "CourseID": "DEMO_CR01", "TransactionDate": "2025-03-10", "Amount": 0.0, "PaymentMethod": "PayPal", "TeacherID": "DEMO_TC01"},
            {"TransactionID": "DEMO_TT02", "UserID": "DEMO_U02", "CourseID": "DEMO_CR02", "TransactionDate": "2025-04-14", "Amount": 149.0, "PaymentMethod": "Credit Card", "TeacherID": "DEMO_TC02"},
            {"TransactionID": "DEMO_TT03", "UserID": "DEMO_U04", "CourseID": "DEMO_CR01", "TransactionDate": "2025-05-20", "Amount": 0.0, "PaymentMethod": "Bank Transfer", "TeacherID": "DEMO_TC01"},
            {"TransactionID": "DEMO_TT04", "UserID": "DEMO_U05", "CourseID": "DEMO_CR03", "TransactionDate": "2025-06-05", "Amount": 199.0, "PaymentMethod": "Credit Card", "TeacherID": "DEMO_TC03"},
        ]
    )
    demo_sheets = align_sheets_to_schema(
        {
            "Users": demo_users,
            "Teachers": demo_teachers,
            "Courses": demo_courses,
            "Transactions": demo_transactions,
        }
    )
    return save_workbook_sheets(demo_sheets, target)


def load_original_users_only() -> tuple[dict[str, pd.DataFrame], Path | None]:
    """
    Load ONLY the Users dataset from data/original/ in read-only mode.
    Teachers, Courses, and Transactions remain intentionally empty so original
    users are never automatically converted into instructors or mixed with synthetic data.
    """
    original_sheets, source_path = load_original_workbook()
    users_only = align_sheets_to_schema({"Users": original_sheets.get("Users", pd.DataFrame())})
    return users_only, source_path


def load_synthetic_csv_datasets(synthetic_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """
    Dynamically load the three generated synthetic CSV files
    (teachers_synthetic.csv, courses_synthetic.csv, transactions_synthetic.csv)
    via load_dataset(). Users stays empty to maintain strict entity separation.
    """
    target_dir = synthetic_dir or SYNTHETIC_DIR
    t_path = target_dir / SYNTHETIC_TEACHERS_CSV.name
    c_path = target_dir / SYNTHETIC_COURSES_CSV.name
    tx_path = target_dir / SYNTHETIC_TRANSACTIONS_CSV.name

    raw: dict[str, pd.DataFrame] = {}
    if t_path.exists():
        raw["Teachers"] = load_dataset(t_path)
    if c_path.exists():
        raw["Courses"] = load_dataset(c_path)
    if tx_path.exists():
        raw["Transactions"] = load_dataset(tx_path)
    return align_sheets_to_schema(raw)


def save_synthetic_csv_datasets(sheets: dict[str, pd.DataFrame], synthetic_dir: Path | None = None) -> None:
    """Persist edits made to synthetic Teachers, Courses, and Transactions back to CSVs."""
    target_dir = ensure_directory_exists(synthetic_dir or SYNTHETIC_DIR)
    teacher_cols = ["TeacherID", "TeacherName", "Age", "Gender", "Expertise", "YearsOfExperience", "TeacherRating"]
    course_cols = ["CourseID", "CourseName", "CourseCategory", "CourseLevel", "CourseRating"]
    tx_cols = ["TransactionID", "CourseID", "TeacherID"]

    if "Teachers" in sheets:
        t_df = sheets["Teachers"].copy()
        cols = [c for c in teacher_cols if c in t_df.columns]
        t_df[cols].to_csv(target_dir / SYNTHETIC_TEACHERS_CSV.name, index=False)
    if "Courses" in sheets:
        c_df = sheets["Courses"].copy()
        cols = [c for c in course_cols if c in c_df.columns]
        c_df[cols].to_csv(target_dir / SYNTHETIC_COURSES_CSV.name, index=False)
    if "Transactions" in sheets:
        tx_df = sheets["Transactions"].copy()
        cols = [c for c in tx_cols if c in tx_df.columns]
        tx_df[cols].to_csv(target_dir / SYNTHETIC_TRANSACTIONS_CSV.name, index=False)


def load_combined_demo_datasets(synthetic_dir: Path | None = None) -> tuple[dict[str, pd.DataFrame], Path | None]:
    """
    Load Original Users (read-only) alongside the Synthetic Instructor, Course,
    and Transaction CSVs in clearly separated tables without merging unrelated entities.
    """
    orig_users, source_path = load_original_users_only()
    syn_sheets = load_synthetic_csv_datasets(synthetic_dir=synthetic_dir)
    combined = align_sheets_to_schema(
        {
            "Users": orig_users["Users"],
            "Teachers": syn_sheets["Teachers"],
            "Courses": syn_sheets["Courses"],
            "Transactions": syn_sheets["Transactions"],
        }
    )
    return combined, source_path


def load_dataset_by_source(source_mode: str) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """
    Load datasets dynamically according to the selected Phase 2 dashboard source mode:
      - 'Original Users Dataset'
      - 'Synthetic Instructor and Course Dataset'
      - 'Combined Demo View'
    """
    if source_mode == DATA_SOURCE_MODES[0]:  # Original Users Dataset
        sheets, orig_path = load_original_users_only()
        meta = {
            "source_mode": source_mode,
            "original_path": str(orig_path) if orig_path else None,
            "synthetic_dir": None,
            "users_origin": "Original Real Users",
            "synthetic_origin": "None",
            "working_counts": {k: len(v) for k, v in sheets.items()},
        }
        return sheets, meta

    if source_mode == DATA_SOURCE_MODES[1]:  # Synthetic Instructor and Course Dataset
        sheets = load_synthetic_csv_datasets()
        meta = {
            "source_mode": source_mode,
            "original_path": None,
            "synthetic_dir": str(SYNTHETIC_DIR),
            "users_origin": "None",
            "synthetic_origin": "SYNTHETIC DEMO DATA (data/synthetic/*.csv)",
            "working_counts": {k: len(v) for k, v in sheets.items()},
        }
        return sheets, meta

    # Combined Demo View (default when exploring full platform demo)
    sheets, orig_path = load_combined_demo_datasets()
    meta = {
        "source_mode": DATA_SOURCE_MODES[2],
        "original_path": str(orig_path) if orig_path else None,
        "synthetic_dir": str(SYNTHETIC_DIR),
        "users_origin": "Original Real Users (Separated)",
        "synthetic_origin": "SYNTHETIC DEMO DATA (data/synthetic/*.csv — Separated)",
        "working_counts": {k: len(v) for k, v in sheets.items()},
    }
    return sheets, meta
