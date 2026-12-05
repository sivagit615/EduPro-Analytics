"""
Data cleaning and preprocessing module for EduPro Analytics.

Transforms raw datasets into standardized, analysis-ready tables saved under
data/processed/ without modifying original source records. All transformations
are transparent, non-destructive by default, and logged for user review.
"""

from pathlib import Path
from typing import Any
import pandas as pd

from config import (
    DEFAULT_VALIDATION_CONFIG,
    PRIMARY_KEYS,
    PROCESSED_DATA_DIR,
    SHEET_NAMES,
    ValidationConfig,
)
from data_loader import save_workbook_sheets
from utils import ensure_directory_exists, is_blank


def standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names by stripping extra whitespace consistently."""
    cleaned = df.copy()
    cleaned.columns = [str(col).strip() for col in cleaned.columns]
    return cleaned


def handle_missing_values(
    df: pd.DataFrame,
    strategy: dict[str, str] | None = None,
) -> pd.DataFrame:
    """
    Apply explicit missing-value handling rules per column.
    Supported strategies: 'keep' (default), 'drop_rows', 'fill_unknown', 'fill_zero'.
    """
    cleaned = df.copy()
    if not strategy or cleaned.empty:
        return cleaned

    for col, rule in strategy.items():
        if col not in cleaned.columns:
            continue
        if rule == "drop_rows":
            cleaned = cleaned[~cleaned[col].apply(is_blank)]
        elif rule == "fill_unknown":
            cleaned[col] = cleaned[col].apply(lambda v: "Unknown" if is_blank(v) else v)
        elif rule == "fill_zero":
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").fillna(0)
    return cleaned.reset_index(drop=True)


def remove_duplicates(
    df: pd.DataFrame,
    subset: list[str] | None = None,
) -> pd.DataFrame:
    """Remove duplicate rows based on full records or specified non-null key columns."""
    if df.empty:
        return df.copy()
    cleaned = df.copy()
    if subset:
        valid_cols = [c for c in subset if c in cleaned.columns]
        if valid_cols:
            return cleaned.drop_duplicates(subset=valid_cols, keep="first").reset_index(drop=True)
    return cleaned.drop_duplicates(keep="first").reset_index(drop=True)


def clean_dataset(df: pd.DataFrame, sheet_name: str | None = None) -> pd.DataFrame:
    """
    Run non-destructive normalization on a single DataFrame:
    - Strip leading/trailing whitespace from string values
    - Normalize Gender, CourseLevel, CourseType, and Email casing where applicable
    - Coerce numeric columns cleanly without dropping original records
    """
    cleaned = standardize_column_names(df)
    if cleaned.empty:
        return cleaned

    for col in cleaned.columns:
        if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
            cleaned[col] = cleaned[col].apply(lambda v: v.strip() if isinstance(v, str) else v)

    if "Email" in cleaned.columns:
        cleaned["Email"] = cleaned["Email"].apply(lambda v: v.lower() if isinstance(v, str) else v)

    if "Gender" in cleaned.columns:
        gender_map = {"male": "Male", "female": "Female", "other": "Other"}
        cleaned["Gender"] = cleaned["Gender"].apply(
            lambda v: gender_map.get(v.lower(), v) if isinstance(v, str) and not is_blank(v) else v
        )

    if "CourseLevel" in cleaned.columns:
        level_map = {"beginner": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}
        cleaned["CourseLevel"] = cleaned["CourseLevel"].apply(
            lambda v: level_map.get(v.lower(), v) if isinstance(v, str) and not is_blank(v) else v
        )

    if "CourseType" in cleaned.columns:
        type_map = {"free": "Free", "paid": "Paid"}
        cleaned["CourseType"] = cleaned["CourseType"].apply(
            lambda v: type_map.get(v.lower(), v) if isinstance(v, str) and not is_blank(v) else v
        )

    numeric_cols = {
        "Age",
        "YearsOfExperience",
        "TeacherRating",
        "CoursePrice",
        "CourseDuration",
        "CourseRating",
        "Amount",
    }
    for col in cleaned.columns:
        if col in numeric_cols:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    if "TransactionDate" in cleaned.columns:
        cleaned["TransactionDate"] = pd.to_datetime(cleaned["TransactionDate"], errors="coerce")

    return cleaned


def clean_workbook_with_review(
    sheets: dict[str, pd.DataFrame],
    config: ValidationConfig | None = None,
    drop_exact_duplicates: bool = False,
    drop_duplicate_ids: bool = False,
    quarantine_invalid_fks: bool = False,
) -> tuple[dict[str, pd.DataFrame], list[dict[str, Any]], dict[str, pd.DataFrame]]:
    """
    Clean all sheets while preserving original input and recording every transformation
    for explicit user review. Never silently drops rows unless the corresponding option
    is explicitly enabled.

    Returns:
        (cleaned_sheets, change_log, quarantined_rows_by_sheet)
    """
    _ = config or DEFAULT_VALIDATION_CONFIG
    cleaned_sheets: dict[str, pd.DataFrame] = {}
    change_log: list[dict[str, Any]] = []
    quarantined: dict[str, pd.DataFrame] = {}

    for sheet in SHEET_NAMES:
        raw_df = sheets.get(sheet, pd.DataFrame()).copy()
        orig_count = len(raw_df)
        df = clean_dataset(raw_df, sheet_name=sheet)

        trimmed_or_normalized = 0
        if not raw_df.empty and not df.empty:
            for col in df.columns:
                if col in raw_df.columns:
                    diff_mask = raw_df[col].fillna("__NA__").astype(str) != df[col].fillna("__NA__").astype(str)
                    trimmed_or_normalized += int(diff_mask.sum())

        dups_removed = 0
        if drop_exact_duplicates and not df.empty:
            before = len(df)
            df = remove_duplicates(df)
            dups_removed = before - len(df)

        dup_ids_removed = 0
        pk = PRIMARY_KEYS[sheet]
        if drop_duplicate_ids and pk in df.columns and not df.empty:
            before = len(df)
            blank_mask = df[pk].apply(is_blank)
            non_blank_df = df[~blank_mask].drop_duplicates(subset=[pk], keep="first")
            df = pd.concat([non_blank_df, df[blank_mask]], ignore_index=True)
            dup_ids_removed = before - len(df)

        cleaned_sheets[sheet] = df
        change_log.append(
            {
                "Sheet": sheet,
                "OriginalRows": orig_count,
                "CleanedRows": len(df),
                "NormalizedCells": trimmed_or_normalized,
                "ExactDuplicatesRemoved": dups_removed,
                "DuplicateIDsRemoved": dup_ids_removed,
                "ForeignKeysQuarantined": 0,
            }
        )

    if quarantine_invalid_fks:
        valid_users = set(cleaned_sheets["Users"]["UserID"].dropna().astype(str)) if not cleaned_sheets["Users"].empty else set()
        valid_teachers = set(cleaned_sheets["Teachers"]["TeacherID"].dropna().astype(str)) if not cleaned_sheets["Teachers"].empty else set()
        valid_courses = set(cleaned_sheets["Courses"]["CourseID"].dropna().astype(str)) if not cleaned_sheets["Courses"].empty else set()

        tx = cleaned_sheets["Transactions"]
        if not tx.empty:
            bad_mask = (~tx["CourseID"].astype(str).isin(valid_courses)) | (
                ~tx["TeacherID"].astype(str).isin(valid_teachers)
            )
            if "UserID" in tx.columns:
                non_blank_u = ~tx["UserID"].apply(is_blank)
                bad_mask = bad_mask | (non_blank_u & ~tx["UserID"].astype(str).isin(valid_users))

            quarantined["Transactions"] = tx[bad_mask].copy()
            cleaned_sheets["Transactions"] = tx[~bad_mask].reset_index(drop=True)
            for item in change_log:
                if item["Sheet"] == "Transactions":
                    item["ForeignKeysQuarantined"] = int(bad_mask.sum())
                    item["CleanedRows"] = len(cleaned_sheets["Transactions"])

    return cleaned_sheets, change_log, quarantined


def save_processed_dataset(df: pd.DataFrame, output_path: Path) -> Path:
    """Persist a single cleaned DataFrame (CSV or Excel) to the processed data directory."""
    ensure_directory_exists(PROCESSED_DATA_DIR)
    ensure_directory_exists(output_path.parent)
    if output_path.suffix.lower() == ".csv":
        df.to_csv(output_path, index=False)
        return output_path
    return save_workbook_sheets({"Data": df}, output_path)
