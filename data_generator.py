"""
Reproducible Synthetic Dataset Generator for EduPro Analytics (Phase 1).

Generates strictly separated demonstration datasets inside data/synthetic/:
  - teachers_synthetic.csv (default: 100 records)
  - courses_synthetic.csv (default: 100 records)
  - transactions_synthetic.csv (default: 10,000 records)

Design guarantees:
  - Uses Pandas and NumPy with a fixed random seed for full reproducibility.
  - Preserves data/original/ and data/processed/ completely untouched.
  - Never converts original Users into Teachers automatically.
  - Enforces a consistent CourseID -> TeacherID mapping so every course has
    one valid assigned instructor and every transaction follows that mapping.
  - Avoids artificial strong correlations between experience, teacher ratings,
    course ratings, and transaction counts.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd

from config import DATA_DIR

SYNTHETIC_DIR: Path = DATA_DIR / "synthetic"

DEFAULT_NUM_TEACHERS: int = 100
DEFAULT_NUM_COURSES: int = 100
DEFAULT_NUM_TRANSACTIONS: int = 10_000
DEFAULT_SEED: int = 42

EXPERTISE_DOMAINS: list[str] = [
    "Data Science",
    "Machine Learning",
    "Artificial Intelligence",
    "Python Programming",
    "Web Development",
    "Cybersecurity",
    "Cloud Computing",
    "UI/UX Design",
    "Digital Marketing",
    "Financial Analytics",
    "Project Management",
    "Business Strategy",
]

COURSE_LEVELS: list[str] = ["Beginner", "Intermediate", "Advanced"]
GENDER_CHOICES: list[str] = ["Female", "Male", "Non-binary"]
GENDER_WEIGHTS: list[float] = [0.47, 0.49, 0.04]

FIRST_NAMES: list[str] = [
    "Aarav", "Abigail", "Adrian", "Aisha", "Alexander", "Amara", "Amelia", "Ananya",
    "Andrew", "Aria", "Benjamin", "Bianca", "Caleb", "Camila", "Carter", "Charlotte",
    "Chloe", "Daniel", "David", "Dev", "Elena", "Elijah", "Elizabeth", "Emily",
    "Ethan", "Evelyn", "Farah", "Gabriel", "Grace", "Hannah", "Harper", "Hassan",
    "Henry", "Isaac", "Isabella", "Jacob", "James", "Jasmine", "Jayden", "Jordan",
    "Joseph", "Julia", "Kabir", "Katherine", "Kavya", "Liam", "Lucas", "Madison",
    "Mason", "Maya", "Meera", "Mia", "Michael", "Nadia", "Natalie", "Nathan",
    "Neha", "Noah", "Nora", "Oliver", "Olivia", "Omar", "Owen", "Priya",
    "Rachel", "Rohan", "Ryan", "Samuel", "Sara", "Sebastian", "Siddharth", "Sofia",
    "Sophia", "Tariq", "Tyler", "Victor", "Vikram", "William", "Zara", "Zoe",
]

LAST_NAMES: list[str] = [
    "Adams", "Agarwal", "Allen", "Alvarez", "Anderson", "Bailey", "Baker", "Banerjee",
    "Bennett", "Bhat", "Brooks", "Brown", "Campbell", "Carter", "Chandra", "Chen",
    "Clark", "Collins", "Cook", "Cooper", "Das", "Davis", "Desai", "Diaz",
    "Edwards", "Evans", "Fisher", "Flores", "Foster", "Garcia", "Ghosh", "Gomez",
    "Gonzalez", "Gray", "Green", "Gupta", "Hall", "Harris", "Hayes", "Hernandez",
    "Hill", "Howard", "Hughes", "Iyer", "Jackson", "James", "Jenkins", "Johnson",
    "Jones", "Joshi", "Kapoor", "Kelly", "Khan", "Kim", "King", "Kulkarni",
    "Lee", "Lewis", "Lopez", "Malhotra", "Martin", "Martinez", "Mehta", "Miller",
    "Mitchell", "Moore", "Morgan", "Morris", "Murphy", "Nair", "Nelson", "Nguyen",
    "Parker", "Patel", "Perez", "Perry", "Peterson", "Phillips", "Powell", "Price",
    "Rao", "Reddy", "Reed", "Reyes", "Richardson", "Rivera", "Roberts", "Robinson",
    "Rodriguez", "Rogers", "Ross", "Russell", "Sanchez", "Sanders", "Scott", "Shah",
    "Sharma", "Singh", "Smith", "Stewart", "Sullivan", "Taylor", "Thomas", "Thompson",
    "Torres", "Turner", "Varma", "Verma", "Walker", "Ward", "Watson", "White",
    "Williams", "Wilson", "Wood", "Wright", "Young",
]

# Curated category-specific topic banks to generate 100+ meaningful, non-repetitive course names
CATEGORY_TOPICS: dict[str, list[str]] = {
    "Data Science": [
        "Exploratory Data Analysis with Pandas",
        "Applied Statistical Inference",
        "Data Wrangling and Feature Pipelines",
        "Probability Modeling for Analysts",
        "Bayesian Thinking in Practice",
        "Time-Series Forecasting Methods",
        "A/B Testing and Experiment Design",
        "SQL Analytics for Decision Making",
        "Data Storytelling and Visual Design",
        "Dimensionality Reduction Techniques",
    ],
    "Machine Learning": [
        "Supervised Learning Foundations",
        "Tree Ensembles and Gradient Boosting",
        "Unsupervised Clustering Workflows",
        "Model Evaluation and Calibration",
        "Practical Feature Engineering",
        "Anomaly Detection Systems",
        "Recommendation Engine Design",
        "Support Vector and Kernel Methods",
        "Production ML Pipelines",
        "Hyperparameter Optimization Labs",
    ],
    "Artificial Intelligence": [
        "Neural Network Architectures",
        "Natural Language Processing Core",
        "Computer Vision with Deep Learning",
        "Transformer Models Explained",
        "Retrieval-Augmented Generation Systems",
        "Reinforcement Learning Principles",
        "Prompt Engineering for Developers",
        "Responsible AI and Fairness Auditing",
        "Multimodal AI Applications",
        "Speech Recognition Fundamentals",
    ],
    "Python Programming": [
        "Clean Pythonic Code Architecture",
        "Object-Oriented Design in Python",
        "Asynchronous Python and Concurrency",
        "Automated Testing with Pytest",
        "Data Structures and Algorithms in Python",
        "Building CLI Tools with Python",
        "Python Packaging and Environments",
        "FastAPI Service Development",
        "Memory Profiling and Optimization",
        "Scripting Automation Workflows",
    ],
    "Web Development": [
        "Modern HTML5 and Semantic CSS",
        "TypeScript Frontend Engineering",
        "Component Architecture with React",
        "RESTful API Design Patterns",
        "PostgreSQL Schema Design",
        "Responsive Layout Systems",
        "Web Accessibility Standards",
        "Authentication and Session Security",
        "State Management in Web Apps",
        "Performance Auditing for Web Apps",
    ],
    "Cybersecurity": [
        "Network Defense and Packet Analysis",
        "Web Application Security Testing",
        "Identity and Access Governance",
        "Cloud Security Posture Management",
        "Incident Response Playbooks",
        "Threat Modeling for Engineers",
        "Cryptography Essentials",
        "Vulnerability Assessment Workflows",
        "Zero-Trust Architecture Concepts",
        "Security Operations Monitoring",
    ],
    "Cloud Computing": [
        "Containers and Docker Fundamentals",
        "Kubernetes Workload Orchestration",
        "Infrastructure as Code with Terraform",
        "Serverless Event Architectures",
        "Distributed Storage Systems",
        "CI/CD Automation Pipelines",
        "Cloud Cost Optimization Strategies",
        "Observability and Log Aggregation",
        "High-Availability System Design",
        "Multi-Region Deployment Patterns",
    ],
    "UI/UX Design": [
        "User Research and Interview Methods",
        "Wireframing and Information Architecture",
        "Design Systems and Component Tokens",
        "Interactive Prototyping Workflows",
        "Usability Testing and Heuristics",
        "Typography and Visual Hierarchy",
        "Mobile-First Interface Design",
        "Inclusive and Accessible Design",
        "Microinteractions and Motion Basics",
        "Design Critique and Handoff",
    ],
    "Digital Marketing": [
        "Search Engine Optimization Strategy",
        "Conversion Rate Optimization Labs",
        "Content Strategy and Editorial Ops",
        "Paid Search Campaign Analytics",
        "Email Lifecycle Automation",
        "Attribution Modeling Fundamentals",
        "Social Media Analytics Frameworks",
        "Landing Page Experimentation",
        "Customer Retention Marketing",
        "Brand Positioning Online",
    ],
    "Financial Analytics": [
        "Corporate Financial Statement Modeling",
        "Portfolio Risk and Return Analysis",
        "Cash Flow Valuation Techniques",
        "Credit Risk Scoring Fundamentals",
        "Budgeting and Variance Analysis",
        "Quantitative Asset Allocation",
        "Fraud Pattern Detection Basics",
        "Fixed Income Analytics",
        "Unit Economics for SaaS",
        "Financial Forecasting in Python",
    ],
    "Project Management": [
        "Agile Delivery and Sprint Planning",
        "Risk Register and Mitigation Planning",
        "Stakeholder Alignment Strategies",
        "Critical Path Scheduling",
        "Kanban Flow Metrics",
        "Program Governance Frameworks",
        "Resource Capacity Forecasting",
        "Scope Control and Change Management",
        "Technical Product Roadmapping",
        "Cross-Functional Team Leadership",
    ],
    "Business Strategy": [
        "Competitive Market Analysis",
        "KPI Tree and OKR Design",
        "Pricing Strategy and Elasticity",
        "Customer Segmentation Analytics",
        "Go-to-Market Execution Planning",
        "Operational Bottleneck Analysis",
        "Platform Business Models",
        "Strategic Decision Analysis",
        "Executive Dashboard Communication",
        "Growth Loop Modeling",
    ],
}


def generate_synthetic_teachers(
    num_teachers: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """
    Generate synthetic instructor records with plausible adult working ages,
    age-compatible non-negative experience, varied expertise domains, and
    ratings in [1.0, 5.0] independent of YearsOfExperience.
    """
    # Generate unique full names deterministically
    all_name_pairs = [
        f"{first} {last}"
        for first in FIRST_NAMES
        for last in LAST_NAMES
    ]
    chosen_name_indices = rng.choice(len(all_name_pairs), size=num_teachers, replace=False)
    teacher_names = [all_name_pairs[i] for i in chosen_name_indices]

    # Plausible adult instructor ages (25 to 62) with realistic spread
    ages = np.clip(np.round(rng.normal(loc=39.5, scale=8.5, size=num_teachers)), 25, 62).astype(int)

    # Experience must be non-negative and compatible with age (career start >= 21)
    max_possible_exp = np.maximum(0, ages - 21)
    # Draw varied experience ratio independently so it stays realistic without extreme clustering
    exp_fractions = rng.beta(a=2.0, b=2.4, size=num_teachers)
    years_exp = np.floor(exp_fractions * (max_possible_exp + 1)).astype(int)
    years_exp = np.clip(years_exp, 0, max_possible_exp)

    genders = rng.choice(GENDER_CHOICES, size=num_teachers, p=GENDER_WEIGHTS)
    expertise = rng.choice(EXPERTISE_DOMAINS, size=num_teachers, replace=True)

    # Generate TeacherRating independently of experience (clipped to [1.0, 5.0])
    raw_ratings = rng.normal(loc=3.65, scale=0.82, size=num_teachers)
    teacher_ratings = np.round(np.clip(raw_ratings, 1.0, 5.0), 2)

    teacher_ids = [f"TC{idx:05d}" for idx in range(1, num_teachers + 1)]

    return pd.DataFrame(
        {
            "TeacherID": teacher_ids,
            "TeacherName": teacher_names,
            "Age": ages,
            "Gender": genders,
            "Expertise": expertise,
            "YearsOfExperience": years_exp,
            "TeacherRating": teacher_ratings,
        }
    )


def generate_synthetic_courses(
    num_courses: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """
    Generate synthetic course records with unique CourseIDs, varied categories,
    Beginner/Intermediate/Advanced levels, meaningful unique names, and
    ratings in [1.0, 5.0] independent of instructor attributes.
    """
    categories_list = list(CATEGORY_TOPICS.keys())
    pool: list[tuple[str, str]] = []
    for cat in categories_list:
        for topic in CATEGORY_TOPICS[cat]:
            pool.append((cat, topic))

    # Shuffle pool; if num_courses exceeds the 120 curated titles, append cohort suffixes
    perm = rng.permutation(len(pool))
    selected_pairs: list[tuple[str, str]] = []
    for idx in range(num_courses):
        if idx < len(perm):
            selected_pairs.append(pool[perm[idx]])
        else:
            base_cat, base_topic = pool[perm[idx % len(perm)]]
            selected_pairs.append((base_cat, f"{base_topic} (Track {idx // len(perm) + 1})"))

    course_categories = [p[0] for p in selected_pairs]
    course_names = [p[1] for p in selected_pairs]

    level_weights = [0.38, 0.36, 0.26]
    course_levels = rng.choice(COURSE_LEVELS, size=num_courses, p=level_weights)

    # Independent varied course ratings in [1.0, 5.0]
    raw_ratings = rng.normal(loc=3.70, scale=0.85, size=num_courses)
    course_ratings = np.round(np.clip(raw_ratings, 1.0, 5.0), 2)

    course_ids = [f"CR{idx:05d}" for idx in range(1, num_courses + 1)]

    return pd.DataFrame(
        {
            "CourseID": course_ids,
            "CourseName": course_names,
            "CourseCategory": course_categories,
            "CourseLevel": course_levels,
            "CourseRating": course_ratings,
        }
    )


def build_consistent_course_teacher_mapping(
    teachers_df: pd.DataFrame,
    courses_df: pd.DataFrame,
    rng: np.random.Generator,
) -> dict[str, str]:
    """
    Create a deterministic, consistent CourseID -> TeacherID assignment.

    - Every course is assigned exactly one valid TeacherID.
    - When num_courses >= num_teachers, every teacher is assigned at least one
      course first (preventing zero-transaction teachers), and any remaining
      courses are distributed across teachers.
    - Shuffled assignment prevents artificial correlation between teacher ratings/
      experience and course ratings.
    """
    teacher_ids = teachers_df["TeacherID"].tolist()
    course_ids = courses_df["CourseID"].tolist()

    shuffled_teachers = list(rng.permutation(teacher_ids))
    shuffled_courses = list(rng.permutation(course_ids))

    mapping: dict[str, str] = {}
    if len(shuffled_courses) >= len(shuffled_teachers):
        # Guarantee each teacher receives at least 1 course
        for i, cid in enumerate(shuffled_courses):
            if i < len(shuffled_teachers):
                mapping[cid] = shuffled_teachers[i]
            else:
                mapping[cid] = str(rng.choice(shuffled_teachers))
    else:
        for i, cid in enumerate(shuffled_courses):
            mapping[cid] = shuffled_teachers[i]

    return mapping


def generate_synthetic_transactions(
    courses_df: pd.DataFrame,
    course_to_teacher: dict[str, str],
    num_transactions: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """
    Generate synthetic transactions following the consistent CourseID -> TeacherID
    mapping, guaranteeing >= 1 transaction per course (and per assigned teacher)
    while producing realistic non-uniform transaction counts across courses.
    """
    course_ids = courses_df["CourseID"].tolist()
    num_courses = len(course_ids)
    if num_transactions < num_courses:
        raise ValueError(
            f"num_transactions ({num_transactions}) must be >= num_courses ({num_courses}) "
            "so every course can have at least one transaction."
        )

    # Guarantee 1 transaction per course first
    guaranteed_courses = list(course_ids)

    # Draw varied popularity weights independently of ratings/experience via Dirichlet
    remaining = num_transactions - num_courses
    popularity_weights = rng.dirichlet(alpha=np.full(num_courses, 1.4))
    extra_courses = list(rng.choice(course_ids, size=remaining, p=popularity_weights))

    all_course_refs = guaranteed_courses + extra_courses
    rng.shuffle(all_course_refs)

    assigned_teachers = [course_to_teacher[cid] for cid in all_course_refs]
    tx_ids = [f"TT{idx:05d}" for idx in range(1, num_transactions + 1)]

    return pd.DataFrame(
        {
            "TransactionID": tx_ids,
            "CourseID": all_course_refs,
            "TeacherID": assigned_teachers,
        }
    )


def generate_all_synthetic_datasets(
    num_teachers: int = DEFAULT_NUM_TEACHERS,
    num_courses: int = DEFAULT_NUM_COURSES,
    num_transactions: int = DEFAULT_NUM_TRANSACTIONS,
    seed: int = DEFAULT_SEED,
    output_dir: Path = SYNTHETIC_DIR,
) -> dict[str, Path]:
    """
    Reproducibly generate and persist teachers_synthetic.csv, courses_synthetic.csv,
    and transactions_synthetic.csv inside data/synthetic/.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    teachers_df = generate_synthetic_teachers(num_teachers=num_teachers, rng=rng)
    courses_df = generate_synthetic_courses(num_courses=num_courses, rng=rng)
    course_to_teacher = build_consistent_course_teacher_mapping(
        teachers_df=teachers_df,
        courses_df=courses_df,
        rng=rng,
    )
    transactions_df = generate_synthetic_transactions(
        courses_df=courses_df,
        course_to_teacher=course_to_teacher,
        num_transactions=num_transactions,
        rng=rng,
    )

    teachers_path = output_dir / "teachers_synthetic.csv"
    courses_path = output_dir / "courses_synthetic.csv"
    transactions_path = output_dir / "transactions_synthetic.csv"

    teachers_df.to_csv(teachers_path, index=False)
    courses_df.to_csv(courses_path, index=False)
    transactions_df.to_csv(transactions_path, index=False)

    return {
        "teachers": teachers_path,
        "courses": courses_path,
        "transactions": transactions_path,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate reproducible EduPro synthetic demonstration CSV datasets."
    )
    parser.add_argument("--teachers", type=int, default=DEFAULT_NUM_TEACHERS, help="Number of instructors")
    parser.add_argument("--courses", type=int, default=DEFAULT_NUM_COURSES, help="Number of courses")
    parser.add_argument("--transactions", type=int, default=DEFAULT_NUM_TRANSACTIONS, help="Number of transactions")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="NumPy RNG seed")
    parser.add_argument("--output-dir", type=Path, default=SYNTHETIC_DIR, help="Output directory")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    paths = generate_all_synthetic_datasets(
        num_teachers=args.teachers,
        num_courses=args.courses,
        num_transactions=args.transactions,
        seed=args.seed,
        output_dir=args.output_dir,
    )
    for key, path in paths.items():
        print(f"Generated {key}: {path}")

