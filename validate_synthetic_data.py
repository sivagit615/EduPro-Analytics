"""
Synthetic Dataset Validation Script for EduPro Analytics (Phase 1).

Verifies all structural, range, uniqueness, completeness, referential integrity,
and statistical non-artificial-correlation requirements for:
  - data/synthetic/teachers_synthetic.csv
  - data/synthetic/courses_synthetic.csv
  - data/synthetic/transactions_synthetic.csv

Prints a comprehensive validation report and raises AssertionError / exits non-zero
if any validation check fails.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import pandas as pd

from config import DATA_DIR, ORIGINAL_DATA_DIR

SYNTHETIC_DIR: Path = DATA_DIR / "synthetic"

EXPECTED_TEACHER_COLS = [
    "TeacherID",
    "TeacherName",
    "Age",
    "Gender",
    "Expertise",
    "YearsOfExperience",
    "TeacherRating",
]
EXPECTED_COURSE_COLS = [
    "CourseID",
    "CourseName",
    "CourseCategory",
    "CourseLevel",
    "CourseRating",
]
EXPECTED_TRANSACTION_COLS = [
    "TransactionID",
    "CourseID",
    "TeacherID",
]


def validate_synthetic_datasets(
    synthetic_dir: Path = SYNTHETIC_DIR,
    expected_teachers: int = 100,
    expected_courses: int = 100,
    expected_transactions: int = 10_000,
) -> dict[str, Any]:
    """Run all Phase 1 validation checks on the generated synthetic CSVs."""
    t_path = synthetic_dir / "teachers_synthetic.csv"
    c_path = synthetic_dir / "courses_synthetic.csv"
    tx_path = synthetic_dir / "transactions_synthetic.csv"

    for p in (t_path, c_path, tx_path):
        if not p.exists():
            raise FileNotFoundError(f"Required synthetic dataset missing: {p}")

    teachers = pd.read_csv(t_path)
    courses = pd.read_csv(c_path)
    transactions = pd.read_csv(tx_path)

    checks: list[tuple[str, bool, str]] = []

    def add_check(name: str, passed: bool, detail: str) -> None:
        checks.append((name, bool(passed), detail))

    # 1. Exact record counts
    add_check(
        "Teacher Count",
        len(teachers) == expected_teachers,
        f"Found {len(teachers)} (expected {expected_teachers})",
    )
    add_check(
        "Course Count",
        len(courses) == expected_courses,
        f"Found {len(courses)} (expected {expected_courses})",
    )
    add_check(
        "Transaction Count",
        len(transactions) == expected_transactions,
        f"Found {len(transactions)} (expected {expected_transactions})",
    )

    # 2. Required columns
    add_check(
        "Teacher Columns",
        list(teachers.columns) == EXPECTED_TEACHER_COLS,
        f"Columns={list(teachers.columns)}",
    )
    add_check(
        "Course Columns",
        list(courses.columns) == EXPECTED_COURSE_COLS,
        f"Columns={list(courses.columns)}",
    )
    add_check(
        "Transaction Columns",
        list(transactions.columns) == EXPECTED_TRANSACTION_COLS,
        f"Columns={list(transactions.columns)}",
    )

    # 3. Duplicate primary keys & duplicate rows
    t_dup_pk = int(teachers["TeacherID"].duplicated().sum())
    c_dup_pk = int(courses["CourseID"].duplicated().sum())
    tx_dup_pk = int(transactions["TransactionID"].duplicated().sum())
    t_dup_rows = int(teachers.duplicated().sum())
    c_dup_rows = int(courses.duplicated().sum())
    tx_dup_rows = int(transactions.duplicated().sum())

    add_check(
        "No Duplicate Primary Keys",
        (t_dup_pk == 0 and c_dup_pk == 0 and tx_dup_pk == 0),
        f"Duplicate IDs -> Teachers={t_dup_pk}, Courses={c_dup_pk}, Transactions={tx_dup_pk}",
    )
    add_check(
        "No Duplicate Full Rows",
        (t_dup_rows == 0 and c_dup_rows == 0 and tx_dup_rows == 0),
        f"Duplicate rows -> Teachers={t_dup_rows}, Courses={c_dup_rows}, Transactions={tx_dup_rows}",
    )

    # 4. Missing required fields
    t_missing = teachers.isna().sum().to_dict()
    c_missing = courses.isna().sum().to_dict()
    tx_missing = transactions.isna().sum().to_dict()
    total_missing = sum(t_missing.values()) + sum(c_missing.values()) + sum(tx_missing.values())
    add_check(
        "No Missing Required Fields",
        total_missing == 0,
        f"Total missing cells={total_missing}",
    )

    # 5. Valid rating ranges [1.0, 5.0]
    t_rat_ok = bool(((teachers["TeacherRating"] >= 1.0) & (teachers["TeacherRating"] <= 5.0)).all())
    c_rat_ok = bool(((courses["CourseRating"] >= 1.0) & (courses["CourseRating"] <= 5.0)).all())
    add_check(
        "Valid TeacherRating Range [1.0, 5.0]",
        t_rat_ok,
        f"Min={teachers['TeacherRating'].min():.2f}, Max={teachers['TeacherRating'].max():.2f}",
    )
    add_check(
        "Valid CourseRating Range [1.0, 5.0]",
        c_rat_ok,
        f"Min={courses['CourseRating'].min():.2f}, Max={courses['CourseRating'].max():.2f}",
    )

    # 6. Valid age and experience values
    age_ok = bool(((teachers["Age"] >= 21) & (teachers["Age"] <= 70)).all())
    exp_nonneg = bool((teachers["YearsOfExperience"] >= 0).all())
    exp_compat = bool(((teachers["Age"] - teachers["YearsOfExperience"]) >= 21).all())
    add_check(
        "Valid Instructor Age & Experience",
        age_ok and exp_nonneg and exp_compat,
        f"Age=[{teachers['Age'].min()}, {teachers['Age'].max()}], "
        f"Exp=[{teachers['YearsOfExperience'].min()}, {teachers['YearsOfExperience'].max()}], "
        f"Min(Age-Exp)={(teachers['Age'] - teachers['YearsOfExperience']).min()}",
    )

    # 7. Course levels check
    allowed_levels = {"Beginner", "Intermediate", "Advanced"}
    levels_ok = set(courses["CourseLevel"].unique()).issubset(allowed_levels) and len(courses["CourseLevel"].unique()) == 3
    add_check(
        "Valid Course Levels",
        levels_ok,
        f"Level counts={courses['CourseLevel'].value_counts().to_dict()}",
    )

    # 8. Foreign key integrity
    valid_tids = set(teachers["TeacherID"])
    valid_cids = set(courses["CourseID"])
    orphan_teachers = int((~transactions["TeacherID"].isin(valid_tids)).sum())
    orphan_courses = int((~transactions["CourseID"].isin(valid_cids)).sum())
    add_check(
        "Transaction Foreign Keys Exist",
        orphan_teachers == 0 and orphan_courses == 0,
        f"Orphan TeacherIDs={orphan_teachers}, Orphan CourseIDs={orphan_courses}",
    )

    # 9. Coverage & non-identical transaction distribution
    tx_per_teacher = transactions.groupby("TeacherID")["TransactionID"].count().reindex(teachers["TeacherID"], fill_value=0)
    tx_per_course = transactions.groupby("CourseID")["TransactionID"].count().reindex(courses["CourseID"], fill_value=0)
    all_t_covered = bool((tx_per_teacher >= 1).all())
    all_c_covered = bool((tx_per_course >= 1).all())
    varied_counts = (tx_per_teacher.nunique() > 1) and (tx_per_course.nunique() > 1)
    add_check(
        "Every Instructor & Course >= 1 Transaction",
        all_t_covered and all_c_covered,
        f"Teacher tx min/max=[{tx_per_teacher.min()}, {tx_per_teacher.max()}], "
        f"Course tx min/max=[{tx_per_course.min()}, {tx_per_course.max()}]",
    )
    add_check(
        "Non-Identical Transaction Counts",
        varied_counts,
        f"Unique teacher counts={tx_per_teacher.nunique()}, Unique course counts={tx_per_course.nunique()}",
    )

    # 10. Consistent course -> instructor mapping
    teachers_per_course = transactions.groupby("CourseID")["TeacherID"].nunique()
    consistent_mapping = (
        len(teachers_per_course) == expected_courses
        and int(teachers_per_course.max()) == 1
        and int(teachers_per_course.min()) == 1
    )
    add_check(
        "Consistent Course-to-Instructor Mapping",
        consistent_mapping,
        f"Courses with exactly 1 assigned teacher: {int((teachers_per_course == 1).sum())}/{expected_courses}",
    )

    # 11. Verify no artificial strong correlations
    course_teacher_pairs = transactions[["CourseID", "TeacherID"]].drop_duplicates()
    merged = (
        courses.merge(course_teacher_pairs, on="CourseID", how="left")
        .merge(teachers, on="TeacherID", how="left")
        .merge(tx_per_course.rename("TxCount").reset_index(), on="CourseID", how="left")
    )
    corr_exp_trat = float(merged["YearsOfExperience"].corr(merged["TeacherRating"]))
    corr_trat_crat = float(merged["TeacherRating"].corr(merged["CourseRating"]))
    corr_trat_tx = float(merged["TeacherRating"].corr(merged["TxCount"]))
    corr_crat_tx = float(merged["CourseRating"].corr(merged["TxCount"]))
    corr_exp_tx = float(merged["YearsOfExperience"].corr(merged["TxCount"]))
    no_strong_corr = all(abs(c) < 0.35 for c in (corr_exp_trat, corr_trat_crat, corr_trat_tx, corr_crat_tx, corr_exp_tx))
    add_check(
        "No Artificial Strong Correlations (|r| < 0.35)",
        no_strong_corr,
        f"r(Exp,TRating)={corr_exp_trat:.3f}, r(TRating,CRating)={corr_trat_crat:.3f}, "
        f"r(TRating,Tx)={corr_trat_tx:.3f}, r(CRating,Tx)={corr_crat_tx:.3f}, r(Exp,Tx)={corr_exp_tx:.3f}",
    )

    # 12. Original data folder preserved
    orig_files = list(ORIGINAL_DATA_DIR.glob("*")) if ORIGINAL_DATA_DIR.exists() else []
    add_check(
        "Original Dataset Directory Preserved",
        len(orig_files) > 0,
        f"Files in data/original/: {[f.name for f in orig_files]}",
    )

    all_passed = all(passed for _, passed, _ in checks)

    return {
        "all_passed": all_passed,
        "checks": checks,
        "teachers": teachers,
        "courses": courses,
        "transactions": transactions,
        "missing": {"Teachers": t_missing, "Courses": c_missing, "Transactions": tx_missing},
        "duplicates": {
            "Teachers": {"pk": t_dup_pk, "rows": t_dup_rows},
            "Courses": {"pk": c_dup_pk, "rows": c_dup_rows},
            "Transactions": {"pk": tx_dup_pk, "rows": tx_dup_rows},
        },
        "tx_per_teacher": tx_per_teacher,
        "tx_per_course": tx_per_course,
        "correlations": {
            "Experience_vs_TeacherRating": round(corr_exp_trat, 4),
            "TeacherRating_vs_CourseRating": round(corr_trat_crat, 4),
            "TeacherRating_vs_TxCount": round(corr_trat_tx, 4),
            "CourseRating_vs_TxCount": round(corr_crat_tx, 4),
            "Experience_vs_TxCount": round(corr_exp_tx, 4),
        },
    }


def print_validation_report(res: dict[str, Any]) -> None:
    """Print a structured console report covering validation checks and Phase 1 stats."""
    print("=" * 72)
    print("EDUPRO SYNTHETIC DATASET VALIDATION REPORT (PHASE 1)")
    print("=" * 72)
    for name, passed, detail in res["checks"]:
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}: {detail}")

    print("\n" + "-" * 72)
    print("RECORD COUNTS & COLUMNS")
    print("-" * 72)
    for label, df in [("Teachers", res["teachers"]), ("Courses", res["courses"]), ("Transactions", res["transactions"])]:
        print(f"{label}: {len(df):,} rows | Columns: {list(df.columns)}")

    print("\n" + "-" * 72)
    print("MISSING VALUE & DUPLICATE SUMMARY")
    print("-" * 72)
    for label in ("Teachers", "Courses", "Transactions"):
        print(f"{label} missing: {res['missing'][label]} | duplicates: {res['duplicates'][label]}")

    print("\n" + "-" * 72)
    print("DESCRIPTIVE CORRELATIONS (VERIFYING NO ARTIFICIAL STRONG SIGNAL)")
    print("-" * 72)
    for k, v in res["correlations"].items():
        print(f"  {k}: r = {v:.4f}")

    print("\n" + "-" * 72)
    print("SAMPLE RECORDS (FIRST 5 ROWS EACH)")
    print("-" * 72)
    print("Teachers sample:\n", res["teachers"].head(5).to_string(index=False))
    print("\nCourses sample:\n", res["courses"].head(5).to_string(index=False))
    print("\nTransactions sample:\n", res["transactions"].head(5).to_string(index=False))
    print("=" * 72)
    print("OVERALL STATUS:", "ALL CHECKS PASSED" if res["all_passed"] else "VALIDATION FAILED")
    print("=" * 72)


if __name__ == "__main__":
    results = validate_synthetic_datasets()
    print_validation_report(results)
    if not results["all_passed"]:
        raise SystemExit(1)

