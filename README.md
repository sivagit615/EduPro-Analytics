# EduPro – Instructor Performance and Course Quality Evaluation

**EduPro Analytics Dashboard** is a modular Python, Plotly, and Streamlit data analytics web application built to evaluate instructor performance, course quality, user demographics, transaction activity, and dataset health on the EduPro online learning platform.

---

## 1. Project Overview & Problem Statement

Educational platforms collect multi-entity operational records spanning learners/users, instructors, courses, and platform transactions. Without unified validation, relational integrity checks, and transparent KPI definitions, evaluating instructor effectiveness and course quality risks either silent data corruption or misleading causal claims.

**EduPro Analytics Dashboard** solves this by:
- Preserving untouched source records in `data/original/` while maintaining an expanded relational working workbook (`data/processed/EduPro_Complete_Dataset.xlsx`).
- Enforcing configurable data quality validation and non-destructive cleaning previews before changes are applied.
- Computing documented, non-causal KPIs and interactive Plotly visualizations across all four entities.
- Providing full CRUD dataset management (with automatic IDs, foreign-key validation, and deletion safeguards) plus CSV, Excel, and Markdown report exports.

---

## 2. Objectives

1. Inspect and preserve the original EduPro platform dataset (`data/original/EduPro Online Platform.xlsx`) without overwriting source files.
2. Provide an expanded 4-sheet workbook schema (`Users`, `Teachers`, `Courses`, `Transactions`) alongside blank entry templates (`EduPro_Data_Template.xlsx`) and strictly isolated demo data (`EduPro_Synthetic_Demo_Data.xlsx`).
3. Detect missing values, duplicates, invalid emails, out-of-range ages/experience/ratings, and broken foreign keys with configurable validation bounds.
4. Enable interactive demographic, instructor performance, course quality, transaction volume, and cross-entity statistical analyses.
5. Support persistent record management and downloadable reports using real computed values only.

---

## 3. Key Features

- **7-Page Interactive Dashboard** styled in Navy, White, and Teal:
  1. **Dashboard Overview**: Executive KPIs, data provenance & missing-field summary, Phase 11 documented KPIs, and Phase 10 cross-entity analytics.
  2. **User Analytics**: Age/gender distributions, documented age groups (`Under 18`, `18–25`, `26–35`, `36–45`, `Above 45`), email domain breakdown, email format validation, and privacy-masked user directory.
  3. **Instructor Analytics**: Rating distributions, experience profiles, expertise comparisons, descriptive experience-vs-rating correlation, and instructor rankings.
  4. **Course Analytics**: Category and level comparisons, rating heatmaps (`Category × Level`), course pricing/duration metrics, and ranked course tables.
  5. **Transaction Analytics**: Volume by instructor, course, category, level, monthly trend, and payment method—strictly distinguishing transactions from confirmed 1:1 enrollments.
  6. **Dataset Management**: Add, Edit, Search, and Delete (with confirmation & dependency checks) for Users, Teachers, Courses, and Transactions.
  7. **Data Quality Report**: Configurable rating/age bounds, all 10 validation checks, original-vs-cleaned row comparison, non-destructive cleaning preview, and issue exports.
- **CSV & Excel Import/Export**: Sidebar upload for `.csv` / `.xlsx` files, filtered CSV downloads per table, full workbook `.xlsx` export, and Markdown executive summary export.

---

## 4. Technology Stack

- **Python 3.10+**
- **Streamlit** (Multi-page web UI & session state management)
- **Pandas & NumPy** (Data processing & statistical correlation calculations)
- **Plotly** (Interactive bar, donut, histogram, scatter, box, line, and heatmap visualizations)
- **OpenPyXL** (Multi-sheet Excel workbook reading, writing, and formatting)
- **Pytest** (Automated unit, integration, and Streamlit smoke tests)

---

## 5. Project Architecture

```text
EduPro_Analytics/
│
├── app.py                          # Main Streamlit entry point & Dashboard Overview
├── config.py                       # Paths, schemas, validation bounds, age groups, theme
├── ui_helpers.py                   # Shared CSS, session state, KPI cards, sidebar controls
├── data_loader.py                  # Read-only original discovery, Excel/CSV I/O, demo builder
├── data_validation.py              # 10-check validation engine & rules documentation
├── data_cleaning.py                # Non-destructive normalization & cleaning review pipeline
├── data_entry.py                   # Template generation & validated CRUD operations
├── kpi_calculations.py             # Domain KPIs & documented Phase 11 formulas
├── analysis.py                     # Aggregations, cross-entity stats, Markdown reporting
├── visualizations.py               # Reusable Navy/Teal Plotly chart builders
├── utils.py                        # Email masking, age bucketing, ID generation, exports
│
├── pages/
│   ├── 1_User_Overview.py          # User Analytics page
│   ├── 2_Instructor_Analytics.py   # Instructor Analytics page
│   ├── 3_Course_Analytics.py       # Course Analytics page
│   ├── 4_Transaction_Analytics.py  # Transaction Analytics page
│   ├── 5_Dataset_Management.py     # CRUD Dataset Management page
│   └── 6_Data_Quality.py           # Data Quality Report & Cleaning Review page
│
├── data/
│   ├── original/                   # Untouched source file (EduPro Online Platform.xlsx)
│   ├── processed/                  # EduPro_Complete_Dataset.xlsx & separated demo data
│   └── templates/                  # EduPro_Data_Template.xlsx
│
├── tests/
│   └── test_edupro.py              # Automated pytest suite
│
├── .streamlit/config.toml          # Theme & browser config
├── requirements.txt
└── README.md
```

---

## 6. Dataset Structure

The working workbook `data/processed/EduPro_Complete_Dataset.xlsx` contains four relational sheets initialized from `data/original/EduPro Online Platform.xlsx`:

| Sheet | Primary Key | Columns | Current Original Records |
| :--- | :--- | :--- | :--- |
| **Users** | `UserID` | `UserID`, `UserName`, `Age`, `Gender`, `Email` | 3,000 |
| **Teachers** | `TeacherID` | `TeacherID`, `UserID` *(optional/nullable)*, `TeacherName`, `Age`, `Gender`, `Expertise`, `YearsOfExperience`, `TeacherRating` | 60 |
| **Courses** | `CourseID` | `CourseID`, `CourseName`, `CourseCategory`, `CourseType`, `CourseLevel`, `CoursePrice`, `CourseDuration`, `CourseRating` | 60 |
| **Transactions** | `TransactionID` | `TransactionID`, `UserID`, `CourseID`, `TransactionDate`, `Amount`, `PaymentMethod`, `TeacherID` | 10,000 |

- **Real vs. Missing vs. Synthetic Data**:
  - `Teachers.UserID` is preserved as blank (`NA`) for original instructors because no confirmed user-to-instructor mapping exists in the source file.
  - `data/processed/EduPro_Synthetic_Demo_Data.xlsx` is strictly isolated for demonstration/testing and is never merged with real records.
  - `data/templates/EduPro_Data_Template.xlsx` provides blank formatted sheets with instructions for external data preparation.

---

## 7. Installation & Execution Instructions

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Verify source dataset** (already placed in `data/original/`):
   Ensure your untouched `.xlsx` or `.csv` dataset is inside `data/original/`.
3. **Run the application**:
   ```bash
   streamlit run app.py
   ```
4. **Run automated tests**:
   ```bash
   pytest -v tests/test_edupro.py
   ```

---

## 8. Data-Entry Instructions

1. Navigate to **Dataset Management** in the sidebar.
2. Select the tab for **Users**, **Instructors (Teachers)**, **Courses**, or **Transactions**.
3. Unique sequential IDs (`U03001`, `TC00061`, `CR00061`, `TT10001`) are generated automatically.
4. For **Instructors**, leave `Confirmed UserID Mapping` as *(Unmapped / Independent Instructor)* unless the instructor is confirmed to match an existing `Users.UserID`. `YearsOfExperience` and `TeacherRating` can be omitted initially and added later via Edit.
5. For **Transactions**, `CourseID` and `TeacherID` are restricted to valid existing records via dropdowns.
6. Deletions require explicit checkbox confirmation and block orphan creation unless cascade deletion is enabled.

---

## 9. Analytics & Documented KPI Formulas

| KPI | Formula | Required Columns | Notes / Caveats |
| :--- | :--- | :--- | :--- |
| **Average Teacher Rating** | $\frac{1}{N}\sum \text{TeacherRating}_i$ | `Teachers[TeacherRating]` | Arithmetic mean over non-null valid ratings |
| **Average Course Rating** | $\frac{1}{M}\sum \text{CourseRating}_j$ | `Courses[CourseRating]` | Arithmetic mean over non-null valid ratings |
| **Rating Consistency Index (Custom)** | $1 - \frac{s}{R_{\max} - R_{\min}}$ | `TeacherRating`, `CourseRating` | Custom $[0, 1]$ descriptive spread index ($s$ = sample SD). Not a standard industry KPI. |
| **Experience–Rating Association** | Pearson $r$, Spearman $\rho$ | `YearsOfExperience`, `TeacherRating` | Descriptive association only; requires $\ge 3$ non-constant pairs. Does **not** imply causation. |
| **Enrollment Influence Ratio** | Share of confirmed enrollments with above-average-rated teachers | `Transactions`, `Teachers[TeacherRating]` | Gated by explicit user confirmation that 1 Transaction = 1 Enrollment. |

---

## 10. Limitations

- **No Confirmed User–Teacher Mapping**: Original instructor records (`TC00001`–`TC00060`) do not include `UserID` links; mappings remain blank unless entered manually.
- **No Completion or Student Outcome Metrics**: Course completion rates, quiz scores, and learner satisfaction surveys per transaction are not present in the dataset.
- **Transaction Volume Skew & Non-Causality**: Two instructors (`TC00042` and `TC00040`) account for over 6,000 of the 10,000 transactions; statistical correlations across instructors and courses are purely descriptive and never establish causal impact.
- **Business Definition Dependency**: Transactions are reported as transaction counts by default rather than validated enrollments unless explicitly confirmed in the sidebar.
