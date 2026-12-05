"""
Key Performance Indicator (KPI) calculation module for EduPro Analytics.

Computes executive summary metrics across users, instructors, courses, and
transactions, plus fully documented Phase 11 KPIs with explicit formulas,
required columns, data availability statuses, and statistical caveats.
"""

from typing import Any
import numpy as np
import pandas as pd

from config import DEFAULT_VALIDATION_CONFIG, ValidationConfig
from utils import format_currency, format_percentage, is_valid_email


def calculate_user_kpis(users_df: pd.DataFrame) -> dict[str, Any]:
    """Compute learner/user demographic and email-validity KPIs."""
    if users_df is None or users_df.empty:
        return {
            "total_users": 0,
            "unique_users": 0,
            "avg_age": None,
            "min_age": None,
            "max_age": None,
            "valid_email_count": 0,
            "valid_email_pct": None,
            "has_data": False,
        }

    ages = pd.to_numeric(users_df.get("Age", pd.Series(dtype=float)), errors="coerce").dropna()
    emails = users_df.get("Email", pd.Series(dtype=str))
    valid_emails = int(emails.apply(is_valid_email).sum()) if len(emails) > 0 else 0
    unique_users = int(users_df["UserID"].dropna().nunique()) if "UserID" in users_df.columns else len(users_df)

    return {
        "total_users": int(len(users_df)),
        "unique_users": unique_users,
        "avg_age": round(float(ages.mean()), 2) if len(ages) > 0 else None,
        "min_age": round(float(ages.min()), 1) if len(ages) > 0 else None,
        "max_age": round(float(ages.max()), 1) if len(ages) > 0 else None,
        "valid_email_count": valid_emails,
        "valid_email_pct": round((valid_emails / len(users_df)) * 100.0, 2) if len(users_df) > 0 else None,
        "has_data": True,
    }


def calculate_instructor_kpis(
    instructors_df: pd.DataFrame,
    courses_df: pd.DataFrame | None = None,
    transactions_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Compute instructor performance KPIs from Teachers and optional Transactions."""
    _ = courses_df
    if instructors_df is None or instructors_df.empty:
        return {
            "total_instructors": 0,
            "rated_instructors": 0,
            "avg_rating": None,
            "highest_rating": None,
            "lowest_rating": None,
            "avg_experience": None,
            "mapped_user_count": 0,
            "active_in_transactions": 0,
            "has_data": False,
        }

    ratings = pd.to_numeric(
        instructors_df.get("TeacherRating", pd.Series(dtype=float)), errors="coerce"
    ).dropna()
    exp = pd.to_numeric(
        instructors_df.get("YearsOfExperience", pd.Series(dtype=float)), errors="coerce"
    ).dropna()
    mapped_users = (
        int(instructors_df["UserID"].dropna().astype(str).str.strip().ne("").sum())
        if "UserID" in instructors_df.columns
        else 0
    )

    active_tx = 0
    if transactions_df is not None and not transactions_df.empty and "TeacherID" in transactions_df.columns:
        active_tx = int(transactions_df["TeacherID"].dropna().nunique())

    return {
        "total_instructors": int(len(instructors_df)),
        "rated_instructors": int(len(ratings)),
        "avg_rating": round(float(ratings.mean()), 2) if len(ratings) > 0 else None,
        "highest_rating": round(float(ratings.max()), 2) if len(ratings) > 0 else None,
        "lowest_rating": round(float(ratings.min()), 2) if len(ratings) > 0 else None,
        "avg_experience": round(float(exp.mean()), 2) if len(exp) > 0 else None,
        "mapped_user_count": mapped_users,
        "active_in_transactions": active_tx,
        "has_data": True,
    }


def calculate_course_kpis(
    courses_df: pd.DataFrame,
    transactions_df: pd.DataFrame | None = None,
) -> dict[str, Any]:
    """Compute course quality KPIs including ratings, categories, pricing, and duration."""
    _ = transactions_df
    if courses_df is None or courses_df.empty:
        return {
            "total_courses": 0,
            "rated_courses": 0,
            "avg_rating": None,
            "highest_rating": None,
            "highest_rated_course": None,
            "lowest_rating": None,
            "lowest_rated_course": None,
            "categories_count": 0,
            "levels_count": 0,
            "avg_price": None,
            "avg_duration": None,
            "has_data": False,
        }

    ratings = pd.to_numeric(
        courses_df.get("CourseRating", pd.Series(dtype=float)), errors="coerce"
    )
    valid_mask = ratings.notna()
    valid_courses = courses_df[valid_mask].copy()
    valid_ratings = ratings[valid_mask]

    highest_name = None
    lowest_name = None
    if not valid_courses.empty and "CourseName" in valid_courses.columns:
        highest_idx = valid_ratings.idxmax()
        lowest_idx = valid_ratings.idxmin()
        highest_name = str(valid_courses.loc[highest_idx, "CourseName"])
        lowest_name = str(valid_courses.loc[lowest_idx, "CourseName"])

    prices = pd.to_numeric(courses_df.get("CoursePrice", pd.Series(dtype=float)), errors="coerce").dropna()
    durations = pd.to_numeric(courses_df.get("CourseDuration", pd.Series(dtype=float)), errors="coerce").dropna()

    return {
        "total_courses": int(len(courses_df)),
        "rated_courses": int(len(valid_ratings)),
        "avg_rating": round(float(valid_ratings.mean()), 2) if len(valid_ratings) > 0 else None,
        "highest_rating": round(float(valid_ratings.max()), 2) if len(valid_ratings) > 0 else None,
        "highest_rated_course": highest_name,
        "lowest_rating": round(float(valid_ratings.min()), 2) if len(valid_ratings) > 0 else None,
        "lowest_rated_course": lowest_name,
        "categories_count": int(courses_df["CourseCategory"].dropna().nunique()) if "CourseCategory" in courses_df.columns else 0,
        "levels_count": int(courses_df["CourseLevel"].dropna().nunique()) if "CourseLevel" in courses_df.columns else 0,
        "avg_price": round(float(prices.mean()), 2) if len(prices) > 0 else None,
        "avg_duration": round(float(durations.mean()), 2) if len(durations) > 0 else None,
        "has_data": True,
    }


def calculate_transaction_kpis(transactions_df: pd.DataFrame) -> dict[str, Any]:
    """Compute transaction volume and optional financial metrics when Amount exists."""
    if transactions_df is None or transactions_df.empty:
        return {
            "total_transactions": 0,
            "unique_courses": 0,
            "unique_teachers": 0,
            "unique_users": 0,
            "total_amount": None,
            "avg_amount": None,
            "has_amount": False,
            "has_data": False,
        }

    amounts = (
        pd.to_numeric(transactions_df["Amount"], errors="coerce").dropna()
        if "Amount" in transactions_df.columns
        else pd.Series(dtype=float)
    )
    has_amount = len(amounts) > 0

    return {
        "total_transactions": int(len(transactions_df)),
        "unique_courses": int(transactions_df["CourseID"].dropna().nunique()) if "CourseID" in transactions_df.columns else 0,
        "unique_teachers": int(transactions_df["TeacherID"].dropna().nunique()) if "TeacherID" in transactions_df.columns else 0,
        "unique_users": int(transactions_df["UserID"].dropna().nunique()) if "UserID" in transactions_df.columns else 0,
        "total_amount": round(float(amounts.sum()), 2) if has_amount else None,
        "avg_amount": round(float(amounts.mean()), 2) if has_amount else None,
        "has_amount": has_amount,
        "has_data": True,
    }


def calculate_documented_kpis(
    teachers_df: pd.DataFrame,
    courses_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
    config: ValidationConfig | None = None,
    transactions_represent_enrollments: bool = False,
) -> list[dict[str, Any]]:
    """
    Calculate the five Phase 11 KPIs with explicit formulas, descriptions,
    required columns, results, and availability status.
    """
    cfg = config or DEFAULT_VALIDATION_CONFIG
    scale_span = max(cfg.rating_max - cfg.rating_min, 1e-9)

    t_ratings = (
        pd.to_numeric(teachers_df["TeacherRating"], errors="coerce").dropna()
        if not teachers_df.empty and "TeacherRating" in teachers_df.columns
        else pd.Series(dtype=float)
    )
    c_ratings = (
        pd.to_numeric(courses_df["CourseRating"], errors="coerce").dropna()
        if not courses_df.empty and "CourseRating" in courses_df.columns
        else pd.Series(dtype=float)
    )

    kpis: list[dict[str, Any]] = []

    # 1. Average Teacher Rating
    if len(t_ratings) > 0:
        avg_t = float(t_ratings.mean())
        kpis.append(
            {
                "name": "Average Teacher Rating",
                "formula": "Mean(TeacherRating) = (1 / N) * sum(TeacherRating_i)",
                "description": f"Arithmetic mean of {len(t_ratings)} valid instructor ratings on a {cfg.rating_min}–{cfg.rating_max} scale.",
                "required_columns": "Teachers[TeacherRating]",
                "value": round(avg_t, 3),
                "formatted_value": f"{avg_t:.2f} / {cfg.rating_max:.0f}",
                "status": "Available",
            }
        )
    else:
        kpis.append(
            {
                "name": "Average Teacher Rating",
                "formula": "Mean(TeacherRating) = (1 / N) * sum(TeacherRating_i)",
                "description": "Arithmetic mean of valid instructor ratings.",
                "required_columns": "Teachers[TeacherRating]",
                "value": None,
                "formatted_value": "Insufficient data",
                "status": "Insufficient Data",
            }
        )

    # 2. Average Course Rating
    if len(c_ratings) > 0:
        avg_c = float(c_ratings.mean())
        kpis.append(
            {
                "name": "Average Course Rating",
                "formula": "Mean(CourseRating) = (1 / M) * sum(CourseRating_j)",
                "description": f"Arithmetic mean of {len(c_ratings)} valid course ratings on a {cfg.rating_min}–{cfg.rating_max} scale.",
                "required_columns": "Courses[CourseRating]",
                "value": round(avg_c, 3),
                "formatted_value": f"{avg_c:.2f} / {cfg.rating_max:.0f}",
                "status": "Available",
            }
        )
    else:
        kpis.append(
            {
                "name": "Average Course Rating",
                "formula": "Mean(CourseRating) = (1 / M) * sum(CourseRating_j)",
                "description": "Arithmetic mean of valid course ratings.",
                "required_columns": "Courses[CourseRating]",
                "value": None,
                "formatted_value": "Insufficient data",
                "status": "Insufficient Data",
            }
        )

    # 3. Rating Consistency Index (custom transparent formula)
    combined_ratings = pd.concat([t_ratings, c_ratings], ignore_index=True)
    if len(t_ratings) >= 2 or len(c_ratings) >= 2:
        std_t = float(t_ratings.std(ddof=1)) if len(t_ratings) >= 2 else None
        std_c = float(c_ratings.std(ddof=1)) if len(c_ratings) >= 2 else None
        rci_t = max(0.0, min(1.0, 1.0 - (std_t / scale_span))) if std_t is not None else None
        rci_c = max(0.0, min(1.0, 1.0 - (std_c / scale_span))) if std_c is not None else None
        overall_std = float(combined_ratings.std(ddof=1)) if len(combined_ratings) >= 2 else 0.0
        overall_rci = max(0.0, min(1.0, 1.0 - (overall_std / scale_span)))
        detail_parts = []
        if rci_t is not None:
            detail_parts.append(f"Teachers RCI={rci_t:.3f} (SD={std_t:.2f})")
        if rci_c is not None:
            detail_parts.append(f"Courses RCI={rci_c:.3f} (SD={std_c:.2f})")
        kpis.append(
            {
                "name": "Rating Consistency Index (Custom)",
                "formula": "RCI = 1 - (s / (RatingMax - RatingMin)), where s is sample standard deviation",
                "description": (
                    "Custom descriptive spread indicator on [0, 1] (1 = zero variance). "
                    "Not a standard industry KPI; sensitive to sample size and rating scale bounds. "
                    + " | ".join(detail_parts)
                ),
                "required_columns": "Teachers[TeacherRating], Courses[CourseRating]",
                "value": round(overall_rci, 3),
                "formatted_value": f"{overall_rci:.3f} (0–1 scale)",
                "status": "Available",
            }
        )
    else:
        kpis.append(
            {
                "name": "Rating Consistency Index (Custom)",
                "formula": "RCI = 1 - (s / (RatingMax - RatingMin))",
                "description": "Custom descriptive spread indicator on [0, 1]. Requires >= 2 valid ratings.",
                "required_columns": "Teachers[TeacherRating], Courses[CourseRating]",
                "value": None,
                "formatted_value": "Insufficient data",
                "status": "Insufficient Data",
            }
        )

    # 4. Experience-Rating Association (Descriptive, non-causal)
    if (
        not teachers_df.empty
        and "YearsOfExperience" in teachers_df.columns
        and "TeacherRating" in teachers_df.columns
    ):
        paired = teachers_df[["YearsOfExperience", "TeacherRating"]].apply(pd.to_numeric, errors="coerce").dropna()
        if len(paired) >= 3 and paired["YearsOfExperience"].std() > 0 and paired["TeacherRating"].std() > 0:
            pearson_r = float(paired["YearsOfExperience"].corr(paired["TeacherRating"], method="pearson"))
            spearman_rho = float(paired["YearsOfExperience"].corr(paired["TeacherRating"], method="spearman"))
            kpis.append(
                {
                    "name": "Experience–Rating Association (Descriptive)",
                    "formula": "Pearson r = Cov(Exp, Rating) / (SD(Exp) * SD(Rating)); Spearman rho = rank correlation",
                    "description": (
                        f"Descriptive association across {len(paired)} instructors: Pearson r={pearson_r:.3f}, "
                        f"Spearman rho={spearman_rho:.3f}. Correlation does NOT imply causation."
                    ),
                    "required_columns": "Teachers[YearsOfExperience, TeacherRating]",
                    "value": round(pearson_r, 3),
                    "formatted_value": f"r = {pearson_r:.3f} (rho = {spearman_rho:.3f})",
                    "status": "Available",
                }
            )
        else:
            kpis.append(
                {
                    "name": "Experience–Rating Association (Descriptive)",
                    "formula": "Pearson r & Spearman rho between YearsOfExperience and TeacherRating",
                    "description": "Insufficient data to calculate this metric. Requires >= 3 teachers with non-constant experience and ratings.",
                    "required_columns": "Teachers[YearsOfExperience, TeacherRating]",
                    "value": None,
                    "formatted_value": "Insufficient data",
                    "status": "Insufficient Data",
                }
            )
    else:
        kpis.append(
            {
                "name": "Experience–Rating Association (Descriptive)",
                "formula": "Pearson r & Spearman rho between YearsOfExperience and TeacherRating",
                "description": "Insufficient data to calculate this metric. Please add the required information.",
                "required_columns": "Teachers[YearsOfExperience, TeacherRating]",
                "value": None,
                "formatted_value": "Insufficient data",
                "status": "Insufficient Data",
            }
        )

    # 5. Enrollment Influence Ratio (Strictly gated by business definition)
    if (
        transactions_represent_enrollments
        and not transactions_df.empty
        and not teachers_df.empty
        and "TeacherID" in transactions_df.columns
        and "TeacherRating" in teachers_df.columns
    ):
        tx_counts = transactions_df.groupby("TeacherID")["TransactionID"].count().reset_index(name="Enrollments")
        merged = teachers_df.merge(tx_counts, on="TeacherID", how="inner")
        merged["TeacherRating"] = pd.to_numeric(merged["TeacherRating"], errors="coerce")
        merged = merged.dropna(subset=["TeacherRating"])
        if len(merged) >= 3 and merged["TeacherRating"].std() > 0 and merged["Enrollments"].std() > 0:
            avg_rat = float(merged["TeacherRating"].mean())
            above_share = float(merged.loc[merged["TeacherRating"] >= avg_rat, "Enrollments"].sum()) / max(
                float(merged["Enrollments"].sum()), 1.0
            )
            corr_val = float(merged["TeacherRating"].corr(merged["Enrollments"], method="spearman"))
            kpis.append(
                {
                    "name": "Enrollment Influence Ratio (Confirmed 1:1 Mode)",
                    "formula": "Share of confirmed enrollments with above-average-rated instructors; Spearman rho(Rating, Enrollments)",
                    "description": (
                        f"Evaluated under confirmed 1-transaction = 1-enrollment definition: "
                        f"{format_percentage(above_share * 100)} of enrollments belong to instructors rated >= {avg_rat:.2f} "
                        f"(Spearman rho={corr_val:.3f}). Descriptive only; not causal."
                    ),
                    "required_columns": "Transactions[TransactionID, TeacherID], Teachers[TeacherRating] + Confirmed Enrollment Definition",
                    "value": round(above_share, 4),
                    "formatted_value": format_percentage(above_share * 100),
                    "status": "Available",
                }
            )
        else:
            kpis.append(
                {
                    "name": "Enrollment Influence Ratio",
                    "formula": "Requires validated enrollments and non-constant instructor ratings",
                    "description": "Insufficient data to calculate this metric. Please add the required information.",
                    "required_columns": "Transactions[TransactionID, TeacherID], Teachers[TeacherRating]",
                    "value": None,
                    "formatted_value": "Insufficient data",
                    "status": "Insufficient Data",
                }
            )
    else:
        kpis.append(
            {
                "name": "Enrollment Influence Ratio",
                "formula": "Gated by business definition (requires confirmed 1:1 transaction-to-enrollment mapping)",
                "description": (
                    "Not calculated by default because a Transaction record is not assumed to equal one validated enrollment "
                    "without business confirmation. Enable the confirmed enrollment definition toggle if validated."
                ),
                "required_columns": "Transactions + Teachers[TeacherRating] + Confirmed Enrollment Definition",
                "value": None,
                "formatted_value": "Definition unconfirmed",
                "status": "Insufficient Data",
            }
        )

    return kpis


def format_kpi_value(value: float | int | None, kind: str = "number") -> str:
    """Format KPI value safely without fabricating missing metrics."""
    if value is None or pd.isna(value):
        return "N/A"
    if kind == "currency":
        return format_currency(value)
    if kind == "pct":
        return format_percentage(value)
    if kind == "int":
        return f"{int(value):,}"
    return f"{float(value):,.2f}"
