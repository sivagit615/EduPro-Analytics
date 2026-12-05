"""
Controlled dataset entry, CRUD management, and template generation module for EduPro Analytics.

Generates structured templates in data/templates/, validates incoming user,
instructor, course, and transaction records against schema and foreign-key rules,
and persists updates to EduPro_Complete_Dataset.xlsx without altering original files.
"""

from pathlib import Path
from typing import Any
import pandas as pd

from config import (
    COMPLETE_DATASET_PATH,
    DATA_TEMPLATE_PATH,
    DEFAULT_VALIDATION_CONFIG,
    ID_PREFIXES,
    PRIMARY_KEYS,
    SHEET_SCHEMAS,
    TEMPLATES_DATA_DIR,
    ValidationConfig,
)
from data_loader import save_workbook_sheets
from utils import ensure_directory_exists, generate_next_id, is_blank, is_valid_email


def generate_entry_template(columns: list[str], output_path: Path) -> Path:
    """Create a structured single-table template file (CSV/Excel) with the specified columns."""
    ensure_directory_exists(output_path.parent)
    template_df = pd.DataFrame(columns=columns)
    if output_path.suffix.lower() == ".csv":
        template_df.to_csv(output_path, index=False)
        return output_path
    return save_workbook_sheets({"Template": template_df}, output_path)


def create_complete_data_template(output_path: Path | None = None) -> Path:
    """
    Create EduPro_Data_Template.xlsx containing all four blank canonical sheets
    (Users, Teachers, Courses, Transactions) plus an Instructions sheet.
    """
    target = output_path or DATA_TEMPLATE_PATH
    ensure_directory_exists(TEMPLATES_DATA_DIR)
    instructions = pd.DataFrame(
        [
            {
                "Sheet": "Users",
                "RequiredColumns": "UserID, UserName, Age, Gender, Email",
                "Notes": "Unique UserID (e.g. U03001), numeric Age, valid Email format.",
            },
            {
                "Sheet": "Teachers",
                "RequiredColumns": "TeacherID, TeacherName, Age, Gender, Expertise",
                "Notes": "Optional UserID links to Users.UserID ONLY when confirmed. YearsOfExperience and TeacherRating may be entered later.",
            },
            {
                "Sheet": "Courses",
                "RequiredColumns": "CourseID, CourseName, CourseCategory, CourseLevel",
                "Notes": "CourseType (Free/Paid), CoursePrice, CourseDuration, and CourseRating (configurable scale) are supported.",
            },
            {
                "Sheet": "Transactions",
                "RequiredColumns": "TransactionID, CourseID, TeacherID",
                "Notes": "CourseID must exist in Courses; TeacherID must exist in Teachers; optional UserID must exist in Users.",
            },
        ]
    )
    template_sheets: dict[str, pd.DataFrame] = {"Instructions": instructions}
    for sheet_name, cols in SHEET_SCHEMAS.items():
        template_sheets[sheet_name] = pd.DataFrame(columns=cols)
    return save_workbook_sheets(template_sheets, target)


def validate_new_record(
    record: dict[str, Any],
    schema: dict[str, Any],
) -> tuple[bool, list[str]]:
    """
    Validate an incoming data-entry record against a declarative schema dictionary.
    Schema keys may include:
      - required: list[str]
      - numeric_bounds: dict[str, tuple[float | None, float | None]]
      - email_fields: list[str]
      - foreign_keys: dict[str, set[str]]
    """
    errors: list[str] = []
    for field in schema.get("required", []):
        if is_blank(record.get(field)):
            errors.append(f"'{field}' is required.")

    for field in schema.get("email_fields", []):
        val = record.get(field)
        if not is_blank(val) and not is_valid_email(val):
            errors.append(f"'{field}' must be a valid email address.")

    for field, (min_v, max_v) in schema.get("numeric_bounds", {}).items():
        val = record.get(field)
        if is_blank(val):
            continue
        try:
            num = float(val)
        except (TypeError, ValueError):
            errors.append(f"'{field}' must be numeric.")
            continue
        if min_v is not None and num < min_v:
            errors.append(f"'{field}' must be >= {min_v}.")
        if max_v is not None and num > max_v:
            errors.append(f"'{field}' must be <= {max_v}.")

    for field, valid_values in schema.get("foreign_keys", {}).items():
        val = record.get(field)
        if is_blank(val):
            continue
        if str(val).strip() not in valid_values:
            errors.append(f"'{field}' value '{val}' does not match an existing parent record.")

    return len(errors) == 0, errors


def build_entity_schema(
    sheet_name: str,
    sheets: dict[str, pd.DataFrame],
    config: ValidationConfig | None = None,
) -> dict[str, Any]:
    """Build validation schema dynamically for Users, Teachers, Courses, or Transactions."""
    cfg = config or DEFAULT_VALIDATION_CONFIG
    users_df = sheets.get("Users", pd.DataFrame())
    teachers_df = sheets.get("Teachers", pd.DataFrame())
    courses_df = sheets.get("Courses", pd.DataFrame())

    valid_users = (
        {str(v).strip() for v in users_df["UserID"].dropna() if not is_blank(v)}
        if "UserID" in users_df.columns
        else set()
    )
    valid_teachers = (
        {str(v).strip() for v in teachers_df["TeacherID"].dropna() if not is_blank(v)}
        if "TeacherID" in teachers_df.columns
        else set()
    )
    valid_courses = (
        {str(v).strip() for v in courses_df["CourseID"].dropna() if not is_blank(v)}
        if "CourseID" in courses_df.columns
        else set()
    )

    if sheet_name == "Users":
        return {
            "required": ["UserID", "UserName", "Age", "Gender", "Email"],
            "email_fields": ["Email"],
            "numeric_bounds": {"Age": (cfg.age_min, cfg.age_max)},
            "foreign_keys": {},
        }
    if sheet_name == "Teachers":
        return {
            "required": ["TeacherID", "TeacherName", "Age", "Gender", "Expertise"],
            "email_fields": [],
            "numeric_bounds": {
                "Age": (cfg.age_min, cfg.age_max),
                "YearsOfExperience": (cfg.experience_min, cfg.experience_max),
                "TeacherRating": (cfg.rating_min, cfg.rating_max),
            },
            "foreign_keys": {"UserID": valid_users},
        }
    if sheet_name == "Courses":
        return {
            "required": ["CourseID", "CourseName", "CourseCategory", "CourseLevel"],
            "email_fields": [],
            "numeric_bounds": {
                "CoursePrice": (cfg.price_min, None),
                "CourseDuration": (cfg.duration_min, None),
                "CourseRating": (cfg.rating_min, cfg.rating_max),
            },
            "foreign_keys": {},
        }
    if sheet_name == "Transactions":
        return {
            "required": ["TransactionID", "CourseID", "TeacherID"],
            "email_fields": [],
            "numeric_bounds": {"Amount": (0.0, None)},
            "foreign_keys": {
                "CourseID": valid_courses,
                "TeacherID": valid_teachers,
                "UserID": valid_users,
            },
        }
    raise ValueError(f"Unsupported sheet name: {sheet_name}")


def _validate_cross_field_rules(sheet_name: str, record: dict[str, Any]) -> list[str]:
    """Check cross-field semantic rules beyond single-column bounds."""
    errors: list[str] = []
    if sheet_name == "Teachers":
        age = record.get("Age")
        exp = record.get("YearsOfExperience")
        if not is_blank(age) and not is_blank(exp):
            try:
                if float(exp) >= float(age):
                    errors.append("YearsOfExperience must be less than Age.")
            except (TypeError, ValueError):
                pass
    if sheet_name == "Courses":
        ctype = str(record.get("CourseType", "")).strip().lower()
        price = record.get("CoursePrice")
        if ctype == "free" and not is_blank(price) and float(price) > 0:
            errors.append("Free courses cannot have a CoursePrice greater than 0.")
        if ctype == "paid" and not is_blank(price) and float(price) <= 0:
            errors.append("Paid courses must have a CoursePrice greater than 0.")
    return errors


def next_record_id(sheets: dict[str, pd.DataFrame], sheet_name: str) -> str:
    """Generate the next sequential unique primary ID for the target sheet."""
    pk = PRIMARY_KEYS[sheet_name]
    prefix = ID_PREFIXES[sheet_name]
    df = sheets.get(sheet_name, pd.DataFrame())
    existing = df[pk] if pk in df.columns else pd.Series(dtype=str)
    return generate_next_id(existing, prefix=prefix, width=5)


def add_sheet_record(
    sheets: dict[str, pd.DataFrame],
    sheet_name: str,
    record: dict[str, Any],
    config: ValidationConfig | None = None,
    persist_path: Path | None = None,
) -> tuple[bool, list[str], dict[str, pd.DataFrame]]:
    """Validate and append a new record to the specified sheet, optionally persisting to Excel."""
    pk = PRIMARY_KEYS[sheet_name]
    working = {k: v.copy() for k, v in sheets.items()}
    df = working.get(sheet_name, pd.DataFrame(columns=SHEET_SCHEMAS[sheet_name])).copy()

    clean_rec = dict(record)
    if is_blank(clean_rec.get(pk)):
        clean_rec[pk] = next_record_id(working, sheet_name)
    else:
        clean_rec[pk] = str(clean_rec[pk]).strip()

    if pk in df.columns and clean_rec[pk] in set(df[pk].dropna().astype(str).str.strip()):
        return False, [f"{pk} '{clean_rec[pk]}' already exists."], sheets

    schema = build_entity_schema(sheet_name, working, config=config)
    ok, errors = validate_new_record(clean_rec, schema)
    errors.extend(_validate_cross_field_rules(sheet_name, clean_rec))
    if not ok or errors:
        return False, errors, sheets

    for col in df.columns:
        clean_rec.setdefault(col, pd.NA)
    if df.empty:
        working[sheet_name] = pd.DataFrame([clean_rec], columns=df.columns)
    else:
        next_idx = len(df)
        df_copy = df.reset_index(drop=True)
        for col in df_copy.columns:
            val = clean_rec.get(col, pd.NA)
            if col == "TransactionDate":
                df_copy[col] = pd.to_datetime(df_copy[col], errors="coerce")
                val = pd.to_datetime(val, errors="coerce")
            elif pd.isna(val) and pd.api.types.is_numeric_dtype(df_copy[col]):
                df_copy[col] = df_copy[col].astype("Float64")
            df_copy.at[next_idx, col] = val
        working[sheet_name] = df_copy
    if sheet_name == "Transactions" and "TransactionDate" in working[sheet_name].columns:
        working[sheet_name]["TransactionDate"] = pd.to_datetime(working[sheet_name]["TransactionDate"], errors="coerce")

    if persist_path is not None:
        save_workbook_sheets(working, persist_path)

    return True, [f"Record {clean_rec[pk]} added to {sheet_name}."], working


def update_sheet_record(
    sheets: dict[str, pd.DataFrame],
    sheet_name: str,
    record_id: str,
    updated_fields: dict[str, Any],
    config: ValidationConfig | None = None,
    persist_path: Path | None = None,
) -> tuple[bool, list[str], dict[str, pd.DataFrame]]:
    """Validate and update an existing record by primary key."""
    pk = PRIMARY_KEYS[sheet_name]
    working = {k: v.copy() for k, v in sheets.items()}
    df = working.get(sheet_name, pd.DataFrame())
    if df.empty or pk not in df.columns:
        return False, [f"No records found in {sheet_name}."], sheets

    mask = df[pk].astype(str).str.strip() == str(record_id).strip()
    if not mask.any():
        return False, [f"{pk} '{record_id}' not found."], sheets

    idx = df.index[mask][0]
    merged_rec = df.loc[idx].to_dict()
    for k, v in updated_fields.items():
        if k != pk:
            merged_rec[k] = v

    schema = build_entity_schema(sheet_name, working, config=config)
    ok, errors = validate_new_record(merged_rec, schema)
    errors.extend(_validate_cross_field_rules(sheet_name, merged_rec))
    if not ok or errors:
        return False, errors, sheets

    for k, v in merged_rec.items():
        if k in df.columns:
            if k == "TransactionDate":
                df.at[idx, k] = pd.to_datetime(v, errors="coerce")
            else:
                df.at[idx, k] = v

    working[sheet_name] = df
    if persist_path is not None:
        save_workbook_sheets(working, persist_path)

    return True, [f"Record {record_id} updated in {sheet_name}."], working


def get_record_dependencies(
    sheets: dict[str, pd.DataFrame],
    sheet_name: str,
    record_id: str,
) -> dict[str, int]:
    """Count dependent rows referencing record_id across related sheets."""
    deps: dict[str, int] = {}
    rid = str(record_id).strip()
    tx = sheets.get("Transactions", pd.DataFrame())
    teachers = sheets.get("Teachers", pd.DataFrame())

    if sheet_name == "Users":
        if not teachers.empty and "UserID" in teachers.columns:
            deps["Teachers (UserID mapping)"] = int((teachers["UserID"].astype(str).str.strip() == rid).sum())
        if not tx.empty and "UserID" in tx.columns:
            deps["Transactions"] = int((tx["UserID"].astype(str).str.strip() == rid).sum())
    elif sheet_name == "Teachers":
        if not tx.empty and "TeacherID" in tx.columns:
            deps["Transactions"] = int((tx["TeacherID"].astype(str).str.strip() == rid).sum())
    elif sheet_name == "Courses":
        if not tx.empty and "CourseID" in tx.columns:
            deps["Transactions"] = int((tx["CourseID"].astype(str).str.strip() == rid).sum())

    return {k: v for k, v in deps.items() if v > 0}


def delete_sheet_record(
    sheets: dict[str, pd.DataFrame],
    sheet_name: str,
    record_id: str,
    allow_orphan_cascade: bool = False,
    persist_path: Path | None = None,
) -> tuple[bool, list[str], dict[str, pd.DataFrame]]:
    """
    Delete a record by primary ID after checking foreign-key dependencies.
    Blocks deletion if dependent transactions exist unless allow_orphan_cascade=True.
    """
    pk = PRIMARY_KEYS[sheet_name]
    working = {k: v.copy() for k, v in sheets.items()}
    df = working.get(sheet_name, pd.DataFrame())
    if df.empty or pk not in df.columns:
        return False, [f"No records found in {sheet_name}."], sheets

    rid = str(record_id).strip()
    mask = df[pk].astype(str).str.strip() == rid
    if not mask.any():
        return False, [f"{pk} '{rid}' not found."], sheets

    deps = get_record_dependencies(working, sheet_name, rid)
    if deps and not allow_orphan_cascade:
        dep_msg = ", ".join(f"{k}: {v}" for k, v in deps.items())
        return (
            False,
            [f"Cannot delete {rid} because dependent records exist ({dep_msg}). Remove dependencies or enable cascade deletion."],
            sheets,
        )

    working[sheet_name] = df[~mask].reset_index(drop=True)

    if allow_orphan_cascade and deps:
        if sheet_name == "Users":
            if "UserID" in working["Teachers"].columns:
                t_mask = working["Teachers"]["UserID"].astype(str).str.strip() == rid
                working["Teachers"].loc[t_mask, "UserID"] = pd.NA
            if "UserID" in working["Transactions"].columns:
                tx_mask = working["Transactions"]["UserID"].astype(str).str.strip() == rid
                working["Transactions"] = working["Transactions"][~tx_mask].reset_index(drop=True)
        elif sheet_name == "Teachers" and "TeacherID" in working["Transactions"].columns:
            tx_mask = working["Transactions"]["TeacherID"].astype(str).str.strip() == rid
            working["Transactions"] = working["Transactions"][~tx_mask].reset_index(drop=True)
        elif sheet_name == "Courses" and "CourseID" in working["Transactions"].columns:
            tx_mask = working["Transactions"]["CourseID"].astype(str).str.strip() == rid
            working["Transactions"] = working["Transactions"][~tx_mask].reset_index(drop=True)

    if persist_path is not None:
        save_workbook_sheets(working, persist_path)

    return True, [f"Record {rid} deleted from {sheet_name}."], working


def search_sheet_records(df: pd.DataFrame, query: str) -> pd.DataFrame:
    """Filter a DataFrame by case-insensitive substring match across all columns."""
    if df.empty or not query or not query.strip():
        return df
    q = query.strip().lower()
    mask = pd.Series(False, index=df.index)
    for col in df.columns:
        mask = mask | df[col].fillna("").astype(str).str.lower().str.contains(q, regex=False)
    return df[mask]


def append_record_to_processed(
    record: dict[str, Any],
    target_path: Path | None = None,
    sheet_name: str = "Users",
) -> pd.DataFrame:
    """Append a validated record to a processed Excel workbook and return the updated sheet."""
    from data_loader import align_sheets_to_schema, load_workbook_sheets

    path = target_path or COMPLETE_DATASET_PATH
    if path.exists():
        sheets = align_sheets_to_schema(load_workbook_sheets(path))
    else:
        sheets = align_sheets_to_schema({})

    ok, messages, updated = add_sheet_record(sheets, sheet_name, record, persist_path=path)
    if not ok:
        raise ValueError("; ".join(messages))
    return updated[sheet_name]
