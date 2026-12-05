"""
Comprehensive pytest suite for EduPro Analytics covering Phase 16 test areas:
dataset loading, CSV/Excel imports, validation, CRUD operations, deletion
referential integrity, KPIs, analytics/filters, Plotly charts, exports,
and Streamlit AppTest smoke verification.
"""

from io import BytesIO
from pathlib import Path
import sys
import pandas as pd
import plotly.graph_objects as go
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from analysis import (
    analyze_user_demographics,
    build_masked_user_directory,
    evaluate_course_quality,
    evaluate_instructor_performance,
    generate_summary_report_markdown,
    run_combined_analytics,
)
from config import ValidationConfig
from data_cleaning import clean_workbook_with_review
from data_entry import (
    add_sheet_record,
    create_complete_data_template,
    delete_sheet_record,
    search_sheet_records,
    update_sheet_record,
)
from data_loader import (
    align_sheets_to_schema,
    create_synthetic_demo_workbook,
    load_dataset,
    load_dataset_by_source,
    load_original_workbook,
    load_uploaded_dataset,
    load_workbook_sheets,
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
from utils import categorize_age, dataframe_to_csv_bytes, mask_email, mask_users_dataframe, workbooks_to_excel_bytes
from visualizations import (
    plot_box,
    plot_correlation_scatter,
    plot_distribution_bar,
    plot_heatmap,
    plot_histogram,
    plot_pie_or_donut,
    plot_ranking_horizontal_bar,
    plot_time_series,
)


class _DummyUpload:
    """Simple in-memory upload object mimicking Streamlit UploadedFile."""

    def __init__(self, name: str, data: bytes) -> None:
        self.name = name
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


@pytest.fixture
def sample_sheets() -> dict[str, pd.DataFrame]:
    """Build a small isolated multi-sheet fixture for deterministic unit tests."""
    users = pd.DataFrame(
        [
            {"UserID": "U00001", "UserName": "alice", "Age": 21, "Gender": "Female", "Email": "alice@gmail.com"},
            {"UserID": "U00002", "UserName": "bob", "Age": 34, "Gender": "Male", "Email": "bob@yahoo.com"},
            {"UserID": "U00003", "UserName": "carol", "Age": 48, "Gender": "Female", "Email": "carol@outlook.com"},
        ]
    )
    teachers = pd.DataFrame(
        [
            {"TeacherID": "TC00001", "UserID": "U00003", "TeacherName": "Carol Prof", "Age": 48, "Gender": "Female", "Expertise": "Data Science", "YearsOfExperience": 12, "TeacherRating": 4.8},
            {"TeacherID": "TC00002", "UserID": pd.NA, "TeacherName": "Dan Mentor", "Age": 39, "Gender": "Male", "Expertise": "Cybersecurity", "YearsOfExperience": 8, "TeacherRating": 4.1},
            {"TeacherID": "TC00003", "UserID": pd.NA, "TeacherName": "Eva Coach", "Age": 30, "Gender": "Female", "Expertise": "Design", "YearsOfExperience": 3, "TeacherRating": 3.5},
        ]
    )
    courses = pd.DataFrame(
        [
            {"CourseID": "CR00001", "CourseName": "Python 101", "CourseCategory": "Data Science", "CourseType": "Free", "CourseLevel": "Beginner", "CoursePrice": 0.0, "CourseDuration": 10.0, "CourseRating": 4.7},
            {"CourseID": "CR00002", "CourseName": "SecOps Pro", "CourseCategory": "Cybersecurity", "CourseType": "Paid", "CourseLevel": "Intermediate", "CoursePrice": 120.0, "CourseDuration": 20.0, "CourseRating": 4.2},
            {"CourseID": "CR00003", "CourseName": "UX Lab", "CourseCategory": "Design", "CourseType": "Paid", "CourseLevel": "Advanced", "CoursePrice": 150.0, "CourseDuration": 15.0, "CourseRating": 3.8},
        ]
    )
    transactions = pd.DataFrame(
        [
            {"TransactionID": "TT00001", "UserID": "U00001", "CourseID": "CR00001", "TransactionDate": "2025-01-15", "Amount": 0.0, "PaymentMethod": "PayPal", "TeacherID": "TC00001"},
            {"TransactionID": "TT00002", "UserID": "U00002", "CourseID": "CR00002", "TransactionDate": "2025-02-10", "Amount": 120.0, "PaymentMethod": "Credit Card", "TeacherID": "TC00002"},
            {"TransactionID": "TT00003", "UserID": "U00001", "CourseID": "CR00003", "TransactionDate": "2025-02-18", "Amount": 150.0, "PaymentMethod": "Bank Transfer", "TeacherID": "TC00003"},
            {"TransactionID": "TT00004", "UserID": "U00002", "CourseID": "CR00001", "TransactionDate": "2025-03-01", "Amount": 0.0, "PaymentMethod": "PayPal", "TeacherID": "TC00001"},
        ]
    )
    return align_sheets_to_schema(
        {"Users": users, "Teachers": teachers, "Courses": courses, "Transactions": transactions}
    )


def test_original_dataset_loading() -> None:
    """1. Dataset loading: verify original dataset loads read-only with all 4 sheets."""
    sheets, src_path = load_original_workbook()
    assert src_path is not None and src_path.exists()
    assert len(sheets["Users"]) == 3000
    assert len(sheets["Teachers"]) == 60
    assert len(sheets["Courses"]) == 60
    assert len(sheets["Transactions"]) == 10000
    assert "UserID" in sheets["Teachers"].columns
    assert sheets["Teachers"]["UserID"].isna().all()


def test_csv_and_excel_imports(sample_sheets: dict[str, pd.DataFrame], tmp_path: Path) -> None:
    """2. Excel and CSV imports: verify both CSV and multi-sheet XLSX uploads work."""
    csv_bytes = dataframe_to_csv_bytes(sample_sheets["Users"])
    csv_loaded = load_uploaded_dataset(_DummyUpload("users.csv", csv_bytes), target_sheet="Users")
    assert len(csv_loaded["Users"]) == 3
    assert set(csv_loaded.keys()) == {"Users", "Teachers", "Courses", "Transactions"}

    xlsx_bytes = workbooks_to_excel_bytes(sample_sheets)
    xlsx_loaded = load_uploaded_dataset(_DummyUpload("book.xlsx", xlsx_bytes))
    assert len(xlsx_loaded["Transactions"]) == 4

    csv_file = tmp_path / "u.csv"
    csv_file.write_bytes(csv_bytes)
    assert len(load_dataset(csv_file)) == 3


def test_data_validation_and_cleaning(sample_sheets: dict[str, pd.DataFrame]) -> None:
    """3. Data validation & cleaning: detect email, rating, age, exp, duplicate, and FK errors."""
    dirty = {k: v.copy() for k, v in sample_sheets.items()}
    dirty["Users"].loc[0, "Email"] = "invalid-email"
    dirty["Users"].loc[1, "Age"] = 5
    dirty["Users"] = pd.concat([dirty["Users"], dirty["Users"].iloc[[0]]], ignore_index=True)
    dirty["Teachers"].loc[0, "TeacherRating"] = 7.5
    dirty["Teachers"].loc[1, "YearsOfExperience"] = 99
    dirty["Courses"].loc[0, "CourseRating"] = 0.2
    dirty["Transactions"].loc[0, "CourseID"] = "CR99999"

    report = validate_workbook(dirty, config=ValidationConfig(rating_min=1.0, rating_max=5.0))
    categories = set(report["issues_df"]["Category"].tolist())
    assert "Invalid Email" in categories
    assert "Invalid Age" in categories
    assert "Duplicate ID" in categories
    assert "Invalid Teacher Rating" in categories
    assert "Invalid Course Rating" in categories
    assert "Invalid Experience" in categories
    assert "Invalid Foreign Key" in categories

    cleaned, log, quarantined = clean_workbook_with_review(
        dirty, drop_exact_duplicates=True, quarantine_invalid_fks=True
    )
    assert len(cleaned["Users"]) == 3
    assert len(quarantined["Transactions"]) == 1
    assert len(cleaned["Transactions"]) == 3
    assert any(item["Sheet"] == "Users" and item["ExactDuplicatesRemoved"] == 1 for item in log)


def test_user_crud(sample_sheets: dict[str, pd.DataFrame]) -> None:
    """4. User creation and editing."""
    ok, msgs, upd = add_sheet_record(
        sample_sheets,
        "Users",
        {"UserName": "frank", "Age": 27, "Gender": "Male", "Email": "frank@example.com"},
    )
    assert ok, msgs
    assert "U00004" in set(upd["Users"]["UserID"])

    bad_ok, _, _ = add_sheet_record(
        upd,
        "Users",
        {"UserID": "U00004", "UserName": "dup", "Age": 22, "Gender": "Male", "Email": "bad_email"},
    )
    assert not bad_ok

    edit_ok, _, upd2 = update_sheet_record(upd, "Users", "U00004", {"Age": 28, "Email": "frank2@example.com"})
    assert edit_ok
    assert int(upd2["Users"].loc[upd2["Users"]["UserID"] == "U00004", "Age"].iloc[0]) == 28


def test_instructor_crud(sample_sheets: dict[str, pd.DataFrame]) -> None:
    """5. Instructor creation and editing with optional UserID mapping."""
    ok, _, upd = add_sheet_record(
        sample_sheets,
        "Teachers",
        {"TeacherName": "Grace Lin", "Age": 36, "Gender": "Female", "Expertise": "AI", "UserID": pd.NA},
    )
    assert ok
    assert "TC00004" in set(upd["Teachers"]["TeacherID"])

    # Invalid UserID FK rejected
    bad_fk, _, _ = add_sheet_record(
        upd,
        "Teachers",
        {"TeacherName": "Bad Map", "Age": 40, "Gender": "Male", "Expertise": "AI", "UserID": "U99999"},
    )
    assert not bad_fk

    edit_ok, _, upd2 = update_sheet_record(upd, "Teachers", "TC00004", {"UserID": "U00001", "TeacherRating": 4.5})
    assert edit_ok
    row = upd2["Teachers"].loc[upd2["Teachers"]["TeacherID"] == "TC00004"].iloc[0]
    assert row["UserID"] == "U00001"
    assert float(row["TeacherRating"]) == 4.5


def test_course_crud(sample_sheets: dict[str, pd.DataFrame]) -> None:
    """6. Course creation and editing."""
    ok, _, upd = add_sheet_record(
        sample_sheets,
        "Courses",
        {"CourseName": "SQL Mastery", "CourseCategory": "Data Science", "CourseType": "Paid", "CourseLevel": "Intermediate", "CoursePrice": 99.0, "CourseDuration": 12.0},
    )
    assert ok
    assert "CR00004" in set(upd["Courses"]["CourseID"])

    bad_free, _, _ = add_sheet_record(
        upd,
        "Courses",
        {"CourseName": "Bad Free", "CourseCategory": "Design", "CourseType": "Free", "CourseLevel": "Beginner", "CoursePrice": 50.0},
    )
    assert not bad_free

    edit_ok, _, upd2 = update_sheet_record(upd, "Courses", "CR00004", {"CourseRating": 4.6})
    assert edit_ok
    assert float(upd2["Courses"].loc[upd2["Courses"]["CourseID"] == "CR00004", "CourseRating"].iloc[0]) == 4.6


def test_transaction_crud_and_deletion(sample_sheets: dict[str, pd.DataFrame]) -> None:
    """7 & 8. Transaction CRUD and referential integrity on deletion."""
    ok, _, upd = add_sheet_record(
        sample_sheets,
        "Transactions",
        {"UserID": "U00001", "CourseID": "CR00001", "TeacherID": "TC00001", "Amount": 0.0, "PaymentMethod": "PayPal"},
    )
    assert ok
    assert "TT00005" in set(upd["Transactions"]["TransactionID"])

    bad_tx, _, _ = add_sheet_record(
        upd,
        "Transactions",
        {"CourseID": "CR99999", "TeacherID": "TC00001"},
    )
    assert not bad_tx

    edit_ok, _, upd2 = update_sheet_record(upd, "Transactions", "TT00005", {"PaymentMethod": "Credit Card"})
    assert edit_ok

    # Deleting a teacher with dependent transactions is blocked without cascade
    del_blocked, _, _ = delete_sheet_record(upd2, "Teachers", "TC00001", allow_orphan_cascade=False)
    assert not del_blocked

    # Deleting transaction directly succeeds
    del_tx_ok, _, upd3 = delete_sheet_record(upd2, "Transactions", "TT00005")
    assert del_tx_ok
    assert "TT00005" not in set(upd3["Transactions"]["TransactionID"])


def test_kpis_and_analytics_and_privacy(sample_sheets: dict[str, pd.DataFrame]) -> None:
    """9 & 10. KPI calculations, documented formulas, age groups, email masking, and search."""
    assert categorize_age(17) == "Under 18"
    assert categorize_age(21) == "18–25"
    assert categorize_age(30) == "26–35"
    assert categorize_age(40) == "36–45"
    assert categorize_age(50) == "Above 45"
    assert mask_email("alice@gmail.com") != "alice@gmail.com"
    assert mask_email("alice@gmail.com").endswith("@gmail.com")

    u_kpis = calculate_user_kpis(sample_sheets["Users"])
    t_kpis = calculate_instructor_kpis(sample_sheets["Teachers"], sample_sheets["Courses"], sample_sheets["Transactions"])
    c_kpis = calculate_course_kpis(sample_sheets["Courses"], sample_sheets["Transactions"])
    tx_kpis = calculate_transaction_kpis(sample_sheets["Transactions"])

    assert u_kpis["total_users"] == 3
    assert t_kpis["avg_rating"] == pytest.approx(4.13, abs=0.01)
    assert c_kpis["highest_rated_course"] == "Python 101"
    assert tx_kpis["total_transactions"] == 4

    doc_unconfirmed = calculate_documented_kpis(
        sample_sheets["Teachers"], sample_sheets["Courses"], sample_sheets["Transactions"], transactions_represent_enrollments=False
    )
    eir_unconfirmed = [k for k in doc_unconfirmed if "Enrollment Influence" in k["name"]][0]
    assert eir_unconfirmed["status"] == "Insufficient Data"

    doc_confirmed = calculate_documented_kpis(
        sample_sheets["Teachers"], sample_sheets["Courses"], sample_sheets["Transactions"], transactions_represent_enrollments=True
    )
    eir_confirmed = [k for k in doc_confirmed if "Enrollment Influence" in k["name"]][0]
    assert eir_confirmed["status"] == "Available"

    combined = run_combined_analytics(sample_sheets["Teachers"], sample_sheets["Courses"], sample_sheets["Transactions"])
    assert combined["teacher_vs_course_rating"]["status"] == "Available"
    assert combined["category_vs_rating"]["status"] == "Available"
    assert len(search_sheet_records(sample_sheets["Courses"], "Python")) == 1
    masked_dir = build_masked_user_directory(sample_sheets["Users"])
    assert "MaskedEmail" in masked_dir.columns
    assert "MaskedUserName" in masked_dir.columns
    assert "alice" not in masked_dir["MaskedUserName"].tolist()
    masked_df = mask_users_dataframe(sample_sheets["Users"])
    assert "alice@gmail.com" not in masked_df["Email"].tolist()
    assert "alice" not in masked_df["UserName"].tolist()
    assert not analyze_user_demographics(sample_sheets["Users"]).empty
    assert not evaluate_instructor_performance(sample_sheets["Teachers"], sample_sheets["Courses"], sample_sheets["Transactions"]).empty
    assert not evaluate_course_quality(sample_sheets["Courses"], sample_sheets["Transactions"]).empty


def test_chart_rendering_and_exports(sample_sheets: dict[str, pd.DataFrame], tmp_path: Path) -> None:
    """11 & 12. Plotly chart rendering (populated & empty) and Excel/CSV/Markdown exports."""
    figs = [
        plot_distribution_bar(sample_sheets["Courses"], "CourseLevel", "CourseRating", "Bar"),
        plot_pie_or_donut(sample_sheets["Users"].groupby("Gender")["UserID"].count().reset_index(), "Gender", "UserID", "Donut"),
        plot_histogram(sample_sheets["Users"], "Age", "Hist"),
        plot_time_series(sample_sheets["Transactions"].groupby("TransactionDate")["TransactionID"].count().reset_index(), "TransactionDate", "TransactionID", "Trend"),
        plot_ranking_horizontal_bar(sample_sheets["Teachers"], "TeacherName", "TeacherRating", "Rank"),
        plot_correlation_scatter(sample_sheets["Teachers"], "YearsOfExperience", "TeacherRating", "Scatter"),
        plot_box(sample_sheets["Courses"], "CourseLevel", "CourseRating", "Box"),
        plot_heatmap(sample_sheets["Courses"], "CourseLevel", "CourseCategory", "CourseRating", "Heat"),
        plot_distribution_bar(pd.DataFrame(), "X", "Y", "Empty"),
    ]
    for fig in figs:
        assert isinstance(fig, go.Figure)

    out_xlsx = save_workbook_sheets(sample_sheets, tmp_path / "out.xlsx")
    assert out_xlsx.exists()
    reloaded = load_workbook_sheets(out_xlsx)
    assert len(reloaded["Users"]) == 3

    tpl_path = create_complete_data_template(tmp_path / "tpl.xlsx")
    assert tpl_path.exists()
    demo_path = create_synthetic_demo_workbook(tmp_path / "demo.xlsx")
    assert demo_path.exists()

    report_md = generate_summary_report_markdown(
        sample_sheets,
        calculate_user_kpis(sample_sheets["Users"]),
        calculate_instructor_kpis(sample_sheets["Teachers"]),
        calculate_course_kpis(sample_sheets["Courses"]),
        calculate_transaction_kpis(sample_sheets["Transactions"]),
        calculate_documented_kpis(sample_sheets["Teachers"], sample_sheets["Courses"], sample_sheets["Transactions"]),
        validate_workbook(sample_sheets),
    )
    assert "EduPro Analytics Executive Summary Report" in report_md


def test_dataset_source_modes() -> None:
    """Verify the 3 Phase 2 dataset source modes maintain strict entity separation."""
    orig_sheets, _ = load_dataset_by_source("Original Users Dataset")
    assert len(orig_sheets["Users"]) == 3000
    assert len(orig_sheets["Teachers"]) == 0
    assert len(orig_sheets["Courses"]) == 0
    assert len(orig_sheets["Transactions"]) == 0

    syn_sheets, _ = load_dataset_by_source("Synthetic Instructor and Course Dataset")
    assert len(syn_sheets["Users"]) == 0
    assert len(syn_sheets["Teachers"]) == 100
    assert len(syn_sheets["Courses"]) == 100
    assert len(syn_sheets["Transactions"]) == 10000

    comb_sheets, _ = load_dataset_by_source("Combined Demo View")
    assert len(comb_sheets["Users"]) == 3000
    assert len(comb_sheets["Teachers"]) == 100
    assert len(comb_sheets["Courses"]) == 100
    assert len(comb_sheets["Transactions"]) == 10000


def test_all_page_modules_load_cleanly() -> None:
    """Verify app.py and all 9 pages/*.py modules compile and expose render callables."""
    import importlib.util

    page_files = [
        ROOT_DIR / "pages" / "1_User_Overview.py",
        ROOT_DIR / "pages" / "2_Instructor_Analytics.py",
        ROOT_DIR / "pages" / "3_Course_Analytics.py",
        ROOT_DIR / "pages" / "4_Transaction_Analytics.py",
        ROOT_DIR / "pages" / "5_Dataset_Management.py",
        ROOT_DIR / "pages" / "6_Data_Quality.py",
        ROOT_DIR / "pages" / "7_Experience_Analytics.py",
        ROOT_DIR / "pages" / "8_Expertise_Analytics.py",
        ROOT_DIR / "pages" / "9_Research_Reports.py",
    ]
    for pf in page_files:
        spec = importlib.util.spec_from_file_location(pf.stem, pf)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert callable(getattr(mod, "render_page", None)), f"{pf.name} missing render_page()"

    app_spec = importlib.util.spec_from_file_location("edupro_app", ROOT_DIR / "app.py")
    assert app_spec is not None and app_spec.loader is not None
    app_mod = importlib.util.module_from_spec(app_spec)
    app_spec.loader.exec_module(app_mod)
    assert callable(getattr(app_mod, "render_dashboard_overview", None))


def test_streamlit_app_smoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify the Streamlit main application and all 9 sub-pages render without exceptions."""
    from streamlit.testing.v1 import AppTest

    st_dir = tmp_path / ".streamlit"
    st_dir.mkdir(parents=True, exist_ok=True)
    (st_dir / "credentials.toml").write_text('[general]\nemail = ""\n', encoding="utf-8")
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))

    targets = [
        ROOT_DIR / "app.py",
        ROOT_DIR / "pages" / "1_User_Overview.py",
        ROOT_DIR / "pages" / "2_Instructor_Analytics.py",
        ROOT_DIR / "pages" / "3_Course_Analytics.py",
        ROOT_DIR / "pages" / "4_Transaction_Analytics.py",
        ROOT_DIR / "pages" / "5_Dataset_Management.py",
        ROOT_DIR / "pages" / "6_Data_Quality.py",
        ROOT_DIR / "pages" / "7_Experience_Analytics.py",
        ROOT_DIR / "pages" / "8_Expertise_Analytics.py",
        ROOT_DIR / "pages" / "9_Research_Reports.py",
    ]
    for target in targets:
        at = AppTest.from_file(str(target), default_timeout=60)
        at.run()
        assert not at.exception, f"{target.name} raised exception: {at.exception}"

