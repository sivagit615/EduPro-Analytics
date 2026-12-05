"""
Data validation and quality profiling module for EduPro Analytics.

Provides schema verification, data type checks, completeness summaries,
duplicate checks, configurable range/format checks, foreign-key integrity
validation, and structured data quality reports.
"""

from typing import Any
import pandas as pd

from config import (
    DEFAULT_VALIDATION_CONFIG,
    PRIMARY_KEYS,
    SHEET_SCHEMAS,
    ValidationConfig,
)
from utils import is_blank, is_valid_email


def validate_required_columns(
    df: pd.DataFrame,
    required_columns: list[str],
) -> tuple[bool, list[str]]:
    """Verify whether all required columns exist and return missing column names."""
    missing = [col for col in required_columns if col not in df.columns]
    return len(missing) == 0, missing


def validate_data_types(
    df: pd.DataFrame,
    expected_dtypes: dict[str, str],
) -> dict[str, str]:
    """
    Check actual DataFrame column types against expected schema definitions.
    Expected dtype tags: 'numeric', 'string', 'datetime'.
    Returns a dictionary of column -> issue description for mismatched columns.
    """
    issues: dict[str, str] = {}
    for col, expected in expected_dtypes.items():
        if col not in df.columns:
            issues[col] = "Missing column"
            continue
        series = df[col].dropna()
        if len(series) == 0:
            continue
        if expected == "numeric":
            coerced = pd.to_numeric(series, errors="coerce")
            bad_count = int(coerced.isna().sum())
            if bad_count > 0:
                issues[col] = f"{bad_count} non-numeric value(s) found"
        elif expected == "datetime":
            coerced = pd.to_datetime(series, errors="coerce")
            bad_count = int(coerced.isna().sum())
            if bad_count > 0:
                issues[col] = f"{bad_count} invalid datetime value(s) found"
        elif expected == "string":
            if not (pd.api.types.is_object_dtype(df[col]) or pd.api.types.is_string_dtype(df[col])):
                issues[col] = f"Expected text/string, found {df[col].dtype}"
    return issues


def check_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-column missing counts and percentages."""
    total = len(df)
    rows = []
    for col in df.columns:
        blank_mask = df[col].apply(is_blank) if total > 0 else pd.Series(dtype=bool)
        missing_count = int(blank_mask.sum()) if total > 0 else 0
        missing_pct = round((missing_count / total) * 100.0, 2) if total > 0 else 0.0
        rows.append(
            {
                "Column": col,
                "MissingCount": missing_count,
                "MissingPct": missing_pct,
                "NonNullCount": total - missing_count,
            }
        )
    return pd.DataFrame(rows)


def check_duplicate_records(
    df: pd.DataFrame,
    key_columns: list[str] | None = None,
) -> int:
    """Count duplicate rows in the dataset (full rows or non-blank key columns)."""
    if df.empty:
        return 0
    if key_columns:
        valid_cols = [c for c in key_columns if c in df.columns]
        if not valid_cols:
            return 0
        non_blank = df.dropna(subset=valid_cols)
        return int(non_blank.duplicated(subset=valid_cols, keep="first").sum())
    return int(df.duplicated(keep="first").sum())


def _numeric_range_issues(
    df: pd.DataFrame,
    col: str,
    min_val: float,
    max_val: float | None = None,
    allow_blank: bool = True,
) -> pd.DataFrame:
    """Identify rows where a numeric column fails parsing or falls outside [min_val, max_val]."""
    if col not in df.columns or df.empty:
        return pd.DataFrame()
    records = []
    for idx, val in df[col].items():
        if is_blank(val):
            if not allow_blank:
                records.append({"RowIndex": idx, "Column": col, "Value": val, "Reason": f"Missing required {col}"})
            continue
        try:
            num = float(val)
        except (TypeError, ValueError):
            records.append({"RowIndex": idx, "Column": col, "Value": val, "Reason": f"Non-numeric {col}"})
            continue
        if num < min_val or (max_val is not None and num > max_val):
            bound_str = f"[{min_val}, {max_val}]" if max_val is not None else f">= {min_val}"
            records.append({"RowIndex": idx, "Column": col, "Value": val, "Reason": f"Out of allowed range {bound_str}"})
    return pd.DataFrame(records)


def generate_quality_report(
    df: pd.DataFrame,
    sheet_name: str = "Dataset",
    config: ValidationConfig | None = None,
) -> dict[str, Any]:
    """Compile a summary dictionary of dataset quality metrics and issues for a single table."""
    cfg = config or DEFAULT_VALIDATION_CONFIG
    expected_cols = SHEET_SCHEMAS.get(sheet_name, list(df.columns))
    cols_ok, missing_cols = validate_required_columns(df, expected_cols)
    missing_df = check_missing_values(df)
    dup_rows = check_duplicate_records(df)

    pk = PRIMARY_KEYS.get(sheet_name)
    dup_ids = check_duplicate_records(df, [pk]) if pk and pk in df.columns else 0

    dtype_specs: dict[str, str] = {}
    if sheet_name == "Users":
        dtype_specs = {"UserID": "string", "UserName": "string", "Age": "numeric", "Gender": "string", "Email": "string"}
    elif sheet_name == "Teachers":
        dtype_specs = {
            "TeacherID": "string",
            "TeacherName": "string",
            "Age": "numeric",
            "Gender": "string",
            "Expertise": "string",
            "YearsOfExperience": "numeric",
            "TeacherRating": "numeric",
        }
    elif sheet_name == "Courses":
        dtype_specs = {
            "CourseID": "string",
            "CourseName": "string",
            "CourseCategory": "string",
            "CourseLevel": "string",
            "CoursePrice": "numeric",
            "CourseDuration": "numeric",
            "CourseRating": "numeric",
        }
    elif sheet_name == "Transactions":
        dtype_specs = {
            "TransactionID": "string",
            "CourseID": "string",
            "TeacherID": "string",
            "TransactionDate": "datetime",
            "Amount": "numeric",
        }
    dtype_issues = validate_data_types(df, dtype_specs)

    return {
        "sheet_name": sheet_name,
        "row_count": len(df),
        "column_count": len(df.columns),
        "schema_valid": cols_ok,
        "missing_columns": missing_cols,
        "missing_summary": missing_df,
        "total_missing_cells": int(missing_df["MissingCount"].sum()) if not missing_df.empty else 0,
        "duplicate_rows": dup_rows,
        "duplicate_ids": dup_ids,
        "dtype_issues": dtype_issues,
        "config": cfg,
    }


def validate_workbook(
    sheets: dict[str, pd.DataFrame],
    config: ValidationConfig | None = None,
) -> dict[str, Any]:
    """
    Run all 10 validation checks across Users, Teachers, Courses, and Transactions.
    Returns structured issue tables, summary metrics, and overall health status.
    """
    cfg = config or DEFAULT_VALIDATION_CONFIG
    users = sheets.get("Users", pd.DataFrame())
    teachers = sheets.get("Teachers", pd.DataFrame())
    courses = sheets.get("Courses", pd.DataFrame())
    transactions = sheets.get("Transactions", pd.DataFrame())

    sheet_reports = {
        name: generate_quality_report(sheets.get(name, pd.DataFrame()), sheet_name=name, config=cfg)
        for name in ("Users", "Teachers", "Courses", "Transactions")
    }

    issues_list: list[dict[str, Any]] = []

    def _append_issues(sheet: str, category: str, severity: str, sub_df: pd.DataFrame, id_col: str | None = None) -> None:
        if sub_df.empty:
            return
        for _, row in sub_df.iterrows():
            issues_list.append(
                {
                    "Sheet": sheet,
                    "Category": category,
                    "Severity": severity,
                    "RowIndex": row.get("RowIndex", ""),
                    "RecordID": row.get(id_col, "") if id_col else "",
                    "Column": row.get("Column", ""),
                    "Value": row.get("Value", ""),
                    "Detail": row.get("Reason", ""),
                }
            )

    # 1. Duplicate IDs
    for s_name, df in [("Users", users), ("Teachers", teachers), ("Courses", courses), ("Transactions", transactions)]:
        pk = PRIMARY_KEYS[s_name]
        if pk in df.columns and not df.empty:
            non_blank_mask = ~df[pk].apply(is_blank)
            dup_mask = non_blank_mask & df[pk].duplicated(keep=False)
            for idx, r in df[dup_mask].iterrows():
                issues_list.append(
                    {
                        "Sheet": s_name,
                        "Category": "Duplicate ID",
                        "Severity": "Error",
                        "RowIndex": idx,
                        "RecordID": r[pk],
                        "Column": pk,
                        "Value": r[pk],
                        "Detail": f"Duplicate {pk} detected",
                    }
                )
            if not df.empty:
                blank_pk = df[df[pk].apply(is_blank)]
                for idx, r in blank_pk.iterrows():
                    issues_list.append(
                        {
                            "Sheet": s_name,
                            "Category": "Missing Primary ID",
                            "Severity": "Error",
                            "RowIndex": idx,
                            "RecordID": "",
                            "Column": pk,
                            "Value": "",
                            "Detail": f"Missing required primary identifier {pk}",
                        }
                    )

    # 2. Users: Invalid Email & Invalid Age
    if not users.empty:
        if "Email" in users.columns:
            for idx, r in users.iterrows():
                email_val = r["Email"]
                if is_blank(email_val):
                    issues_list.append(
                        {
                            "Sheet": "Users",
                            "Category": "Missing Value",
                            "Severity": "Warning",
                            "RowIndex": idx,
                            "RecordID": r.get("UserID", ""),
                            "Column": "Email",
                            "Value": "",
                            "Detail": "Missing email address",
                        }
                    )
                elif not is_valid_email(email_val):
                    issues_list.append(
                        {
                            "Sheet": "Users",
                            "Category": "Invalid Email",
                            "Severity": "Error",
                            "RowIndex": idx,
                            "RecordID": r.get("UserID", ""),
                            "Column": "Email",
                            "Value": email_val,
                            "Detail": "Email fails standard format validation",
                        }
                    )

        age_issues = _numeric_range_issues(users, "Age", cfg.age_min, cfg.age_max, allow_blank=True)
        if not age_issues.empty and "UserID" in users.columns:
            age_issues["UserID"] = age_issues["RowIndex"].map(users["UserID"])
        _append_issues("Users", "Invalid Age", "Error", age_issues, id_col="UserID")

    # 3. Teachers: Invalid Age, Experience, TeacherRating, Experience >= Age, and UserID FK
    if not teachers.empty:
        t_age = _numeric_range_issues(teachers, "Age", cfg.age_min, cfg.age_max, allow_blank=True)
        if not t_age.empty and "TeacherID" in teachers.columns:
            t_age["TeacherID"] = t_age["RowIndex"].map(teachers["TeacherID"])
        _append_issues("Teachers", "Invalid Age", "Error", t_age, id_col="TeacherID")

        t_exp = _numeric_range_issues(teachers, "YearsOfExperience", cfg.experience_min, cfg.experience_max, allow_blank=True)
        if not t_exp.empty and "TeacherID" in teachers.columns:
            t_exp["TeacherID"] = t_exp["RowIndex"].map(teachers["TeacherID"])
        _append_issues("Teachers", "Invalid Experience", "Error", t_exp, id_col="TeacherID")

        t_rat = _numeric_range_issues(teachers, "TeacherRating", cfg.rating_min, cfg.rating_max, allow_blank=True)
        if not t_rat.empty and "TeacherID" in teachers.columns:
            t_rat["TeacherID"] = t_rat["RowIndex"].map(teachers["TeacherID"])
        _append_issues("Teachers", "Invalid Teacher Rating", "Error", t_rat, id_col="TeacherID")

        if "Age" in teachers.columns and "YearsOfExperience" in teachers.columns:
            for idx, r in teachers.iterrows():
                if not is_blank(r["Age"]) and not is_blank(r["YearsOfExperience"]):
                    try:
                        if float(r["YearsOfExperience"]) >= float(r["Age"]):
                            issues_list.append(
                                {
                                    "Sheet": "Teachers",
                                    "Category": "Consistency Check",
                                    "Severity": "Warning",
                                    "RowIndex": idx,
                                    "RecordID": r.get("TeacherID", ""),
                                    "Column": "YearsOfExperience",
                                    "Value": r["YearsOfExperience"],
                                    "Detail": f"YearsOfExperience ({r['YearsOfExperience']}) >= Age ({r['Age']})",
                                }
                            )
                    except (TypeError, ValueError):
                        pass

        if "UserID" in teachers.columns and "UserID" in users.columns:
            valid_user_ids = {str(v).strip() for v in users["UserID"].dropna() if not is_blank(v)}
            for idx, r in teachers.iterrows():
                uid = r["UserID"]
                if not is_blank(uid) and str(uid).strip() not in valid_user_ids:
                    issues_list.append(
                        {
                            "Sheet": "Teachers",
                            "Category": "Invalid Foreign Key",
                            "Severity": "Error",
                            "RowIndex": idx,
                            "RecordID": r.get("TeacherID", ""),
                            "Column": "UserID",
                            "Value": uid,
                            "Detail": f"Mapped UserID '{uid}' does not exist in Users sheet",
                        }
                    )

    # 4. Courses: Rating, Price, Duration, Free vs Paid consistency
    if not courses.empty:
        c_rat = _numeric_range_issues(courses, "CourseRating", cfg.rating_min, cfg.rating_max, allow_blank=True)
        if not c_rat.empty and "CourseID" in courses.columns:
            c_rat["CourseID"] = c_rat["RowIndex"].map(courses["CourseID"])
        _append_issues("Courses", "Invalid Course Rating", "Error", c_rat, id_col="CourseID")

        c_price = _numeric_range_issues(courses, "CoursePrice", cfg.price_min, None, allow_blank=True)
        if not c_price.empty and "CourseID" in courses.columns:
            c_price["CourseID"] = c_price["RowIndex"].map(courses["CourseID"])
        _append_issues("Courses", "Invalid Course Price", "Error", c_price, id_col="CourseID")

        c_dur = _numeric_range_issues(courses, "CourseDuration", cfg.duration_min, None, allow_blank=True)
        if not c_dur.empty and "CourseID" in courses.columns:
            c_dur["CourseID"] = c_dur["RowIndex"].map(courses["CourseID"])
        _append_issues("Courses", "Invalid Course Duration", "Error", c_dur, id_col="CourseID")

        if "CourseType" in courses.columns and "CoursePrice" in courses.columns:
            for idx, r in courses.iterrows():
                if not is_blank(r["CourseType"]) and not is_blank(r["CoursePrice"]):
                    try:
                        price = float(r["CoursePrice"])
                        ctype = str(r["CourseType"]).strip().lower()
                        if ctype == "free" and price > 0:
                            issues_list.append(
                                {
                                    "Sheet": "Courses",
                                    "Category": "Consistency Check",
                                    "Severity": "Warning",
                                    "RowIndex": idx,
                                    "RecordID": r.get("CourseID", ""),
                                    "Column": "CoursePrice",
                                    "Value": price,
                                    "Detail": "CourseType is 'Free' but CoursePrice > 0",
                                }
                            )
                        elif ctype == "paid" and price <= 0:
                            issues_list.append(
                                {
                                    "Sheet": "Courses",
                                    "Category": "Consistency Check",
                                    "Severity": "Warning",
                                    "RowIndex": idx,
                                    "RecordID": r.get("CourseID", ""),
                                    "Column": "CoursePrice",
                                    "Value": price,
                                    "Detail": "CourseType is 'Paid' but CoursePrice <= 0",
                                }
                            )
                    except (TypeError, ValueError):
                        pass

    # 5. Transactions: Foreign Keys (CourseID, TeacherID, UserID) & Amount
    if not transactions.empty:
        valid_course_ids = (
            {str(v).strip() for v in courses["CourseID"].dropna() if not is_blank(v)}
            if "CourseID" in courses.columns
            else set()
        )
        valid_teacher_ids = (
            {str(v).strip() for v in teachers["TeacherID"].dropna() if not is_blank(v)}
            if "TeacherID" in teachers.columns
            else set()
        )
        valid_user_ids = (
            {str(v).strip() for v in users["UserID"].dropna() if not is_blank(v)}
            if "UserID" in users.columns
            else set()
        )

        for idx, r in transactions.iterrows():
            tid = r.get("TransactionID", "")
            cid = r.get("CourseID", pd.NA)
            tcid = r.get("TeacherID", pd.NA)
            uid = r.get("UserID", pd.NA)

            if is_blank(cid) or str(cid).strip() not in valid_course_ids:
                issues_list.append(
                    {
                        "Sheet": "Transactions",
                        "Category": "Invalid Foreign Key",
                        "Severity": "Error",
                        "RowIndex": idx,
                        "RecordID": tid,
                        "Column": "CourseID",
                        "Value": cid,
                        "Detail": f"CourseID '{cid}' not found in Courses sheet",
                    }
                )
            if is_blank(tcid) or str(tcid).strip() not in valid_teacher_ids:
                issues_list.append(
                    {
                        "Sheet": "Transactions",
                        "Category": "Invalid Foreign Key",
                        "Severity": "Error",
                        "RowIndex": idx,
                        "RecordID": tid,
                        "Column": "TeacherID",
                        "Value": tcid,
                        "Detail": f"TeacherID '{tcid}' not found in Teachers sheet",
                    }
                )
            if not is_blank(uid) and str(uid).strip() not in valid_user_ids:
                issues_list.append(
                    {
                        "Sheet": "Transactions",
                        "Category": "Invalid Foreign Key",
                        "Severity": "Error",
                        "RowIndex": idx,
                        "RecordID": tid,
                        "Column": "UserID",
                        "Value": uid,
                        "Detail": f"UserID '{uid}' not found in Users sheet",
                    }
                )

        tx_amt = _numeric_range_issues(transactions, "Amount", 0.0, None, allow_blank=True)
        if not tx_amt.empty and "TransactionID" in transactions.columns:
            tx_amt["TransactionID"] = tx_amt["RowIndex"].map(transactions["TransactionID"])
        _append_issues("Transactions", "Invalid Amount", "Error", tx_amt, id_col="TransactionID")

    issues_df = pd.DataFrame(
        issues_list,
        columns=["Sheet", "Category", "Severity", "RowIndex", "RecordID", "Column", "Value", "Detail"],
    )

    total_errors = int((issues_df["Severity"] == "Error").sum()) if not issues_df.empty else 0
    total_warnings = int((issues_df["Severity"] == "Warning").sum()) if not issues_df.empty else 0
    total_dups = sum(r["duplicate_rows"] for r in sheet_reports.values())

    return {
        "sheet_reports": sheet_reports,
        "issues_df": issues_df,
        "total_issues": len(issues_df),
        "total_errors": total_errors,
        "total_warnings": total_warnings,
        "total_duplicate_rows": total_dups,
        "config": cfg,
    }


def get_validation_rules_documentation(config: ValidationConfig | None = None) -> list[dict[str, str]]:
    """Return structured documentation explaining every active validation rule."""
    cfg = config or DEFAULT_VALIDATION_CONFIG
    return [
        {
            "Rule": "Missing Value Detection",
            "Scope": "All Sheets",
            "Criteria": "Identifies null, NaN, and whitespace-only cells per column (note: Teachers.UserID is intentionally optional when no user mapping is confirmed).",
        },
        {
            "Rule": "Duplicate Record & ID Detection",
            "Scope": "Users, Teachers, Courses, Transactions",
            "Criteria": "Flags exact duplicate rows and duplicate primary IDs (UserID, TeacherID, CourseID, TransactionID).",
        },
        {
            "Rule": "Email Format Validation",
            "Scope": "Users.Email",
            "Criteria": "Requires standard local@domain.tld format; flags malformed or missing addresses without deleting users.",
        },
        {
            "Rule": "Age Bounds Validation",
            "Scope": "Users.Age, Teachers.Age",
            "Criteria": f"Must be numeric within [{cfg.age_min}, {cfg.age_max}].",
        },
        {
            "Rule": "Experience Bounds & Consistency",
            "Scope": "Teachers.YearsOfExperience",
            "Criteria": f"Must be numeric within [{cfg.experience_min}, {cfg.experience_max}] and strictly less than Age when both are present.",
        },
        {
            "Rule": "Configurable Rating Scale",
            "Scope": "Teachers.TeacherRating, Courses.CourseRating",
            "Criteria": f"Must be numeric within [{cfg.rating_min}, {cfg.rating_max}] (adjustable in Data Quality settings).",
        },
        {
            "Rule": "Foreign-Key Integrity",
            "Scope": "Transactions & Teachers",
            "Criteria": "Transactions.CourseID -> Courses.CourseID; Transactions.TeacherID -> Teachers.TeacherID; non-blank UserID -> Users.UserID.",
        },
        {
            "Rule": "Course Price & Type Consistency",
            "Scope": "Courses",
            "Criteria": "Free courses should have CoursePrice == 0; Paid courses should have CoursePrice > 0; Price and Duration must be non-negative.",
        },
    ]
