"""
Analytical aggregation and evaluation module for EduPro Analytics.

Provides domain-specific analytical functions for user demographics,
instructor performance evaluation, course quality scoring, transaction
breakdowns, combined cross-table statistical analyses, and summary reporting.
"""

from typing import Any
import pandas as pd

from config import AGE_GROUP_LABELS
from utils import categorize_age, extract_email_domain, is_valid_email, mask_email, mask_username


def analyze_user_demographics(users_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate user counts and age metrics across documented age-group and gender segments."""
    if users_df is None or users_df.empty:
        return pd.DataFrame(columns=["AgeGroup", "Gender", "UserCount", "AverageAge"])

    df = users_df.copy()
    df["AgeNum"] = pd.to_numeric(df.get("Age"), errors="coerce")
    df["AgeGroup"] = df["AgeNum"].apply(categorize_age)
    df["GenderClean"] = df.get("Gender", pd.Series("Unknown", index=df.index)).fillna("Unknown")

    grouped = (
        df.groupby(["AgeGroup", "GenderClean"], dropna=False)
        .agg(UserCount=("UserID", "count"), AverageAge=("AgeNum", "mean"))
        .reset_index()
        .rename(columns={"GenderClean": "Gender"})
    )
    grouped["AverageAge"] = grouped["AverageAge"].round(2)

    order_map = {label: idx for idx, label in enumerate(AGE_GROUP_LABELS)}
    grouped["_sort"] = grouped["AgeGroup"].map(lambda x: order_map.get(x, 999))
    grouped = grouped.sort_values(["_sort", "Gender"]).drop(columns=["_sort"]).reset_index(drop=True)
    return grouped


def summarize_user_age_groups(users_df: pd.DataFrame) -> pd.DataFrame:
    """Summarize user counts and percentages by documented age-group boundaries."""
    if users_df is None or users_df.empty:
        return pd.DataFrame(columns=["AgeGroup", "UserCount", "Percentage"])

    df = users_df.copy()
    df["AgeGroup"] = pd.to_numeric(df.get("Age"), errors="coerce").apply(categorize_age)
    counts = df["AgeGroup"].value_counts().reindex(AGE_GROUP_LABELS, fill_value=0).reset_index()
    counts.columns = ["AgeGroup", "UserCount"]
    extra = df[~df["AgeGroup"].isin(AGE_GROUP_LABELS)]["AgeGroup"].value_counts().reset_index()
    extra.columns = ["AgeGroup", "UserCount"]
    combined = pd.concat([counts, extra], ignore_index=True)
    combined = combined[combined["UserCount"] > 0].reset_index(drop=True)
    total = max(len(df), 1)
    combined["Percentage"] = ((combined["UserCount"] / total) * 100.0).round(2)
    return combined


def summarize_email_domains(users_df: pd.DataFrame, top_n: int = 12) -> pd.DataFrame:
    """Compute email domain counts and validity breakdown."""
    if users_df is None or users_df.empty or "Email" not in users_df.columns:
        return pd.DataFrame(columns=["Domain", "UserCount", "Percentage"])
    domains = users_df["Email"].apply(extract_email_domain)
    counts = domains.value_counts().head(top_n).reset_index()
    counts.columns = ["Domain", "UserCount"]
    counts["Percentage"] = ((counts["UserCount"] / max(len(users_df), 1)) * 100.0).round(2)
    return counts


def build_masked_user_directory(users_df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of Users with UserName and Email masked for safe directory display."""
    if users_df is None or users_df.empty:
        return pd.DataFrame(columns=["UserID", "MaskedUserName", "Age", "AgeGroup", "Gender", "MaskedEmail", "EmailValid"])
    df = users_df.copy()
    df["AgeGroup"] = pd.to_numeric(df.get("Age"), errors="coerce").apply(categorize_age)
    df["MaskedUserName"] = df["UserName"].apply(mask_username) if "UserName" in df.columns else ""
    df["MaskedEmail"] = df["Email"].apply(mask_email) if "Email" in df.columns else ""
    df["EmailValid"] = df["Email"].apply(is_valid_email) if "Email" in df.columns else False
    cols = [c for c in ["UserID", "MaskedUserName", "Age", "AgeGroup", "Gender", "MaskedEmail", "EmailValid"] if c in df.columns]
    return df[cols]


def evaluate_instructor_performance(
    instructors_df: pd.DataFrame,
    courses_df: pd.DataFrame | None = None,
    transactions_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Compute comparative instructor performance table including optional transaction counts,
    unique courses linked through transactions, and ranking (only for valid ratings).
    """
    if instructors_df is None or instructors_df.empty:
        return pd.DataFrame()

    derived_cols = [
        "TransactionCount",
        "UniqueCourses",
        "TotalTransactionAmount",
        "AvgLinkedCourseRating",
        "RatingRank",
    ]
    df = instructors_df.drop(columns=[c for c in derived_cols if c in instructors_df.columns]).copy()
    df["TeacherRating"] = pd.to_numeric(df.get("TeacherRating"), errors="coerce")
    df["YearsOfExperience"] = pd.to_numeric(df.get("YearsOfExperience"), errors="coerce")
    df["Age"] = pd.to_numeric(df.get("Age"), errors="coerce")

    if transactions_df is not None and not transactions_df.empty and "TeacherID" in transactions_df.columns:
        tx_agg = (
            transactions_df.groupby("TeacherID")
            .agg(
                TransactionCount=("TransactionID", "count"),
                UniqueCourses=("CourseID", "nunique") if "CourseID" in transactions_df.columns else ("TransactionID", "count"),
            )
            .reset_index()
        )
        if "Amount" in transactions_df.columns:
            amt_agg = transactions_df.groupby("TeacherID")["Amount"].sum().reset_index(name="TotalTransactionAmount")
            tx_agg = tx_agg.merge(amt_agg, on="TeacherID", how="left")

        if courses_df is not None and not courses_df.empty and "CourseRating" in courses_df.columns:
            tx_with_course = transactions_df.merge(
                courses_df[["CourseID", "CourseRating"]], on="CourseID", how="left"
            )
            cr_agg = (
                tx_with_course.groupby("TeacherID")["CourseRating"]
                .mean()
                .reset_index(name="AvgLinkedCourseRating")
            )
            cr_agg["AvgLinkedCourseRating"] = cr_agg["AvgLinkedCourseRating"].round(2)
            tx_agg = tx_agg.merge(cr_agg, on="TeacherID", how="left")

        df = df.merge(tx_agg, on="TeacherID", how="left")
        df["TransactionCount"] = df["TransactionCount"].fillna(0).astype(int)
        df["UniqueCourses"] = df["UniqueCourses"].fillna(0).astype(int)
    else:
        df["TransactionCount"] = 0
        df["UniqueCourses"] = 0

    df["RatingRank"] = pd.NA
    valid_mask = df["TeacherRating"].notna()
    if valid_mask.any():
        df.loc[valid_mask, "RatingRank"] = (
            df.loc[valid_mask, "TeacherRating"].rank(ascending=False, method="min").astype(int)
        )
        df = df.sort_values(["TeacherRating", "TransactionCount"], ascending=[False, False], na_position="last")

    return df.reset_index(drop=True)


def analyze_expertise_performance(instructors_df: pd.DataFrame, transactions_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """Aggregate instructor counts, average ratings, experience, and transactions by Expertise."""
    perf = evaluate_instructor_performance(instructors_df, transactions_df=transactions_df)
    if perf.empty or "Expertise" not in perf.columns:
        return pd.DataFrame()
    grouped = (
        perf.groupby("Expertise", dropna=False)
        .agg(
            InstructorCount=("TeacherID", "count"),
            AvgTeacherRating=("TeacherRating", "mean"),
            AvgExperience=("YearsOfExperience", "mean"),
            TotalTransactions=("TransactionCount", "sum"),
        )
        .reset_index()
        .sort_values("AvgTeacherRating", ascending=False, na_position="last")
    )
    grouped["AvgTeacherRating"] = grouped["AvgTeacherRating"].round(2)
    grouped["AvgExperience"] = grouped["AvgExperience"].round(2)
    return grouped.reset_index(drop=True)


def evaluate_course_quality(
    courses_df: pd.DataFrame,
    transactions_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Compute course quality indicators, transaction reach, and rating rankings."""
    if courses_df is None or courses_df.empty:
        return pd.DataFrame()

    derived_cols = [
        "TransactionCount",
        "UniqueTeachers",
        "TotalTransactionAmount",
        "RatingRank",
    ]
    df = courses_df.drop(columns=[c for c in derived_cols if c in courses_df.columns]).copy()
    for col in ("CourseRating", "CoursePrice", "CourseDuration"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if transactions_df is not None and not transactions_df.empty and "CourseID" in transactions_df.columns:
        tx_agg = (
            transactions_df.groupby("CourseID")
            .agg(
                TransactionCount=("TransactionID", "count"),
                UniqueTeachers=("TeacherID", "nunique") if "TeacherID" in transactions_df.columns else ("TransactionID", "count"),
            )
            .reset_index()
        )
        if "Amount" in transactions_df.columns:
            amt_agg = transactions_df.groupby("CourseID")["Amount"].sum().reset_index(name="TotalTransactionAmount")
            tx_agg = tx_agg.merge(amt_agg, on="CourseID", how="left")
        df = df.merge(tx_agg, on="CourseID", how="left")
        df["TransactionCount"] = df["TransactionCount"].fillna(0).astype(int)
    else:
        df["TransactionCount"] = 0

    df["RatingRank"] = pd.NA
    if "CourseRating" in df.columns and df["CourseRating"].notna().any():
        mask = df["CourseRating"].notna()
        df.loc[mask, "RatingRank"] = df.loc[mask, "CourseRating"].rank(ascending=False, method="min").astype(int)
        df = df.sort_values(["CourseRating", "TransactionCount"], ascending=[False, False], na_position="last")

    return df.reset_index(drop=True)


def analyze_course_groupings(
    courses_df: pd.DataFrame,
    group_col: str,
    transactions_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Aggregate course counts, ratings, prices, and transactions by CourseCategory or CourseLevel."""
    quality = evaluate_course_quality(courses_df, transactions_df=transactions_df)
    if quality.empty or group_col not in quality.columns:
        return pd.DataFrame()
    agg_dict: dict[str, tuple[str, str]] = {
        "CourseCount": ("CourseID", "count"),
        "AvgCourseRating": ("CourseRating", "mean"),
        "MinCourseRating": ("CourseRating", "min"),
        "MaxCourseRating": ("CourseRating", "max"),
        "TotalTransactions": ("TransactionCount", "sum"),
    }
    if "CoursePrice" in quality.columns:
        agg_dict["AvgCoursePrice"] = ("CoursePrice", "mean")
    grouped = quality.groupby(group_col, dropna=False).agg(**agg_dict).reset_index()
    for col in ("AvgCourseRating", "MinCourseRating", "MaxCourseRating", "AvgCoursePrice"):
        if col in grouped.columns:
            grouped[col] = grouped[col].round(2)
    return grouped.sort_values("AvgCourseRating", ascending=False, na_position="last").reset_index(drop=True)


def enrich_transactions(
    transactions_df: pd.DataFrame,
    courses_df: pd.DataFrame,
    teachers_df: pd.DataFrame,
) -> pd.DataFrame:
    """Join Transactions with Courses and Teachers metadata without dropping unlinked rows."""
    if transactions_df is None or transactions_df.empty:
        return pd.DataFrame()
    df = transactions_df.copy()
    if "TransactionDate" in df.columns:
        df["TransactionDate"] = pd.to_datetime(df["TransactionDate"], errors="coerce")
    if "Amount" in df.columns:
        df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce")

    if courses_df is not None and not courses_df.empty and "CourseID" in courses_df.columns:
        c_cols = [c for c in ["CourseID", "CourseName", "CourseCategory", "CourseLevel", "CourseType", "CourseRating"] if c in courses_df.columns]
        df = df.merge(courses_df[c_cols].drop_duplicates(subset=["CourseID"]), on="CourseID", how="left")

    if teachers_df is not None and not teachers_df.empty and "TeacherID" in teachers_df.columns:
        t_cols = [c for c in ["TeacherID", "TeacherName", "Expertise", "YearsOfExperience", "TeacherRating"] if c in teachers_df.columns]
        df = df.merge(teachers_df[t_cols].drop_duplicates(subset=["TeacherID"]), on="TeacherID", how="left")

    return df


def analyze_transaction_trends(
    transactions_df: pd.DataFrame,
    courses_df: pd.DataFrame | None = None,
    teachers_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Aggregate monthly transaction volume and amount (when TransactionDate is available)."""
    if transactions_df is None or transactions_df.empty:
        return pd.DataFrame()

    df = enrich_transactions(
        transactions_df,
        courses_df if courses_df is not None else pd.DataFrame(),
        teachers_df if teachers_df is not None else pd.DataFrame(),
    )
    if "TransactionDate" not in df.columns or df["TransactionDate"].dropna().empty:
        if "CourseCategory" in df.columns:
            return (
                df.groupby("CourseCategory", dropna=False)["TransactionID"]
                .count()
                .reset_index(name="TransactionCount")
            )
        return pd.DataFrame({"TransactionCount": [len(df)]})

    df["YearMonth"] = df["TransactionDate"].dt.to_period("M").astype(str)
    agg_spec: dict[str, tuple[str, str]] = {"TransactionCount": ("TransactionID", "count")}
    if "Amount" in df.columns and df["Amount"].notna().any():
        agg_spec["TotalAmount"] = ("Amount", "sum")
    monthly = df.groupby("YearMonth").agg(**agg_spec).reset_index().sort_values("YearMonth")
    if "TotalAmount" in monthly.columns:
        monthly["TotalAmount"] = monthly["TotalAmount"].round(2)
    return monthly.reset_index(drop=True)


def run_combined_analytics(
    teachers_df: pd.DataFrame,
    courses_df: pd.DataFrame,
    transactions_df: pd.DataFrame,
) -> dict[str, dict[str, Any]]:
    """
    Execute the six Phase 10 combined analyses with statistical correlation measures,
    transparent explanations, and non-causal disclaimers.
    """
    results: dict[str, dict[str, Any]] = {}
    insufficient_msg = "Insufficient data to calculate this metric. Please add the required information."

    enriched = enrich_transactions(transactions_df, courses_df, teachers_df)

    # 1. Teacher rating vs course rating (via Transactions)
    if (
        not enriched.empty
        and "TeacherRating" in enriched.columns
        and "CourseRating" in enriched.columns
    ):
        pair_df = enriched[["TeacherID", "TeacherName", "CourseID", "CourseName", "TeacherRating", "CourseRating"]].copy()
        pair_df["TeacherRating"] = pd.to_numeric(pair_df["TeacherRating"], errors="coerce")
        pair_df["CourseRating"] = pd.to_numeric(pair_df["CourseRating"], errors="coerce")
        pair_df = pair_df.dropna(subset=["TeacherRating", "CourseRating"])
        agg_teacher_course = (
            pair_df.groupby(["TeacherID", "TeacherName"], dropna=False)
            .agg(
                TeacherRating=("TeacherRating", "first"),
                AvgLinkedCourseRating=("CourseRating", "mean"),
                TransactionCount=("CourseID", "count"),
            )
            .reset_index()
        )
        if len(agg_teacher_course) >= 3 and agg_teacher_course["TeacherRating"].std() > 0 and agg_teacher_course["AvgLinkedCourseRating"].std() > 0:
            r = float(agg_teacher_course["TeacherRating"].corr(agg_teacher_course["AvgLinkedCourseRating"], method="pearson"))
            rho = float(agg_teacher_course["TeacherRating"].corr(agg_teacher_course["AvgLinkedCourseRating"], method="spearman"))
            results["teacher_vs_course_rating"] = {
                "title": "Teacher Rating vs Linked Course Rating",
                "status": "Available",
                "data": agg_teacher_course.round(2),
                "pearson_r": round(r, 3),
                "spearman_rho": round(rho, 3),
                "summary": f"Across {len(agg_teacher_course)} instructors linked through transactions: Pearson r = {r:.3f}, Spearman rho = {rho:.3f}.",
                "caveat": "Correlation describes co-variation across observed links; it does not prove that teacher ratings cause course ratings or vice versa.",
            }
        else:
            results["teacher_vs_course_rating"] = {"title": "Teacher Rating vs Linked Course Rating", "status": "Insufficient Data", "message": insufficient_msg}
    else:
        results["teacher_vs_course_rating"] = {"title": "Teacher Rating vs Linked Course Rating", "status": "Insufficient Data", "message": insufficient_msg}

    # 2. Instructor performance vs transaction count
    inst_perf = evaluate_instructor_performance(teachers_df, courses_df, transactions_df)
    if not inst_perf.empty and inst_perf["TeacherRating"].notna().sum() >= 3 and (inst_perf["TransactionCount"] > 0).any():
        valid = inst_perf.dropna(subset=["TeacherRating"])
        if valid["TeacherRating"].std() > 0 and valid["TransactionCount"].std() > 0:
            r = float(valid["TeacherRating"].corr(valid["TransactionCount"], method="pearson"))
            rho = float(valid["TeacherRating"].corr(valid["TransactionCount"], method="spearman"))
            results["instructor_vs_transactions"] = {
                "title": "Instructor Rating vs Transaction Count",
                "status": "Available",
                "data": valid,
                "pearson_r": round(r, 3),
                "spearman_rho": round(rho, 3),
                "summary": f"Across {len(valid)} rated instructors: Pearson r = {r:.3f}, Spearman rho = {rho:.3f}. Note: check for outlier volume concentrations.",
                "caveat": "High transaction volume does not imply superior teaching quality, and high ratings do not guarantee higher transaction volume.",
            }
        else:
            results["instructor_vs_transactions"] = {"title": "Instructor Rating vs Transaction Count", "status": "Insufficient Data", "message": insufficient_msg}
    else:
        results["instructor_vs_transactions"] = {"title": "Instructor Rating vs Transaction Count", "status": "Insufficient Data", "message": insufficient_msg}

    # 3. Course category vs course rating
    cat_summary = analyze_course_groupings(courses_df, "CourseCategory", transactions_df)
    if not cat_summary.empty and cat_summary["AvgCourseRating"].notna().any():
        results["category_vs_rating"] = {
            "title": "Course Category vs Course Rating",
            "status": "Available",
            "data": cat_summary,
            "summary": f"Evaluated across {len(cat_summary)} course categories. Top mean rating: {cat_summary.iloc[0]['CourseCategory']} ({cat_summary.iloc[0]['AvgCourseRating']:.2f}).",
            "caveat": "Differences across categories reflect observed course ratings in the sample and may depend on category sample size.",
        }
    else:
        results["category_vs_rating"] = {"title": "Course Category vs Course Rating", "status": "Insufficient Data", "message": insufficient_msg}

    # 4. Course level vs course rating
    lvl_summary = analyze_course_groupings(courses_df, "CourseLevel", transactions_df)
    if not lvl_summary.empty and lvl_summary["AvgCourseRating"].notna().any():
        results["level_vs_rating"] = {
            "title": "Course Level vs Course Rating",
            "status": "Available",
            "data": lvl_summary,
            "summary": f"Evaluated across {len(lvl_summary)} course levels. Highest mean rating level: {lvl_summary.iloc[0]['CourseLevel']} ({lvl_summary.iloc[0]['AvgCourseRating']:.2f}).",
            "caveat": "Course difficulty level is associated descriptively with rating distributions, not causally.",
        }
    else:
        results["level_vs_rating"] = {"title": "Course Level vs Course Rating", "status": "Insufficient Data", "message": insufficient_msg}

    # 5. Instructor expertise vs performance
    exp_summary = analyze_expertise_performance(teachers_df, transactions_df)
    if not exp_summary.empty and exp_summary["AvgTeacherRating"].notna().any():
        results["expertise_vs_performance"] = {
            "title": "Instructor Expertise vs Performance",
            "status": "Available",
            "data": exp_summary,
            "summary": f"Evaluated across {len(exp_summary)} expertise domains. Highest mean rating domain: {exp_summary.iloc[0]['Expertise']} ({exp_summary.iloc[0]['AvgTeacherRating']:.2f}).",
            "caveat": "Small domain group sizes can inflate or deflate average ratings; compare alongside InstructorCount.",
        }
    else:
        results["expertise_vs_performance"] = {"title": "Instructor Expertise vs Performance", "status": "Insufficient Data", "message": insufficient_msg}

    # 6. Experience vs performance
    if not inst_perf.empty and inst_perf[["YearsOfExperience", "TeacherRating"]].dropna().shape[0] >= 3:
        valid = inst_perf.dropna(subset=["YearsOfExperience", "TeacherRating"])
        if valid["YearsOfExperience"].std() > 0 and valid["TeacherRating"].std() > 0:
            r = float(valid["YearsOfExperience"].corr(valid["TeacherRating"], method="pearson"))
            rho = float(valid["YearsOfExperience"].corr(valid["TeacherRating"], method="spearman"))
            results["experience_vs_performance"] = {
                "title": "Years of Experience vs Teacher Rating",
                "status": "Available",
                "data": valid,
                "pearson_r": round(r, 3),
                "spearman_rho": round(rho, 3),
                "summary": f"Across {len(valid)} instructors: Pearson r = {r:.3f}, Spearman rho = {rho:.3f}.",
                "caveat": "Years of experience shows descriptive correlation only; never claim that experience causes higher ratings.",
            }
        else:
            results["experience_vs_performance"] = {"title": "Years of Experience vs Teacher Rating", "status": "Insufficient Data", "message": insufficient_msg}
    else:
        results["experience_vs_performance"] = {"title": "Years of Experience vs Teacher Rating", "status": "Insufficient Data", "message": insufficient_msg}

    return results


def generate_summary_report_markdown(
    sheets: dict[str, pd.DataFrame],
    user_kpis: dict[str, Any],
    teacher_kpis: dict[str, Any],
    course_kpis: dict[str, Any],
    tx_kpis: dict[str, Any],
    documented_kpis: list[dict[str, Any]],
    quality_summary: dict[str, Any],
) -> str:
    """Generate a downloadable Markdown executive summary populated with actual dataset metrics."""
    lines = [
        "# EduPro Analytics Executive Summary Report",
        "",
        "## Dataset Overview",
        f"- **Users**: {len(sheets.get('Users', pd.DataFrame())):,} records",
        f"- **Teachers**: {len(sheets.get('Teachers', pd.DataFrame())):,} records (Mapped to Users: {teacher_kpis.get('mapped_user_count', 0)})",
        f"- **Courses**: {len(sheets.get('Courses', pd.DataFrame())):,} records",
        f"- **Transactions**: {len(sheets.get('Transactions', pd.DataFrame())):,} records",
        "",
        "## Key Metrics",
        f"- **Average User Age**: {user_kpis.get('avg_age') if user_kpis.get('avg_age') is not None else 'N/A'} "
        f"(Range: {user_kpis.get('min_age')}–{user_kpis.get('max_age')})",
        f"- **Valid User Emails**: {user_kpis.get('valid_email_count', 0):,} ({user_kpis.get('valid_email_pct', 0)}%)",
        f"- **Average Teacher Rating**: {teacher_kpis.get('avg_rating') if teacher_kpis.get('avg_rating') is not None else 'N/A'}",
        f"- **Average Instructor Experience**: {teacher_kpis.get('avg_experience') if teacher_kpis.get('avg_experience') is not None else 'N/A'} years",
        f"- **Average Course Rating**: {course_kpis.get('avg_rating') if course_kpis.get('avg_rating') is not None else 'N/A'}",
        f"- **Highest Rated Course**: {course_kpis.get('highest_rated_course') or 'N/A'} ({course_kpis.get('highest_rating') or 'N/A'})",
        f"- **Lowest Rated Course**: {course_kpis.get('lowest_rated_course') or 'N/A'} ({course_kpis.get('lowest_rating') or 'N/A'})",
        f"- **Total Transactions**: {tx_kpis.get('total_transactions', 0):,}",
    ]
    if tx_kpis.get("has_amount"):
        lines.append(f"- **Total Transaction Amount**: ${tx_kpis.get('total_amount', 0):,.2f}")

    lines.extend(["", "## Documented KPIs (Phase 11)"])
    for kpi in documented_kpis:
        lines.append(
            f"- **{kpi['name']}** [{kpi['status']}]: `{kpi['formatted_value']}` — Formula: `{kpi['formula']}`"
        )

    lines.extend(
        [
            "",
            "## Data Quality Summary",
            f"- **Validation Errors**: {quality_summary.get('total_errors', 0)}",
            f"- **Validation Warnings**: {quality_summary.get('total_warnings', 0)}",
            f"- **Duplicate Rows**: {quality_summary.get('total_duplicate_rows', 0)}",
            "",
            "## Analytical Notes & Limitations",
            "- Statistical associations (Pearson r, Spearman rho) do not establish causation.",
            "- Transactions are counted as transaction events unless explicitly confirmed as 1:1 student enrollments.",
        ]
    )
    return "\n".join(lines)
