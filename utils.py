"""
Shared utility helpers for the EduPro Analytics application.

Provides formatting helpers, directory management, email masking and domain
extraction, age-group categorization, sequential ID generation, and export
serialization helpers.
"""

from io import BytesIO
from pathlib import Path
import re
from typing import Any
import pandas as pd

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def ensure_directory_exists(directory: Path) -> Path:
    """Create the target directory if it does not exist and return its Path."""
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def list_dataset_files(
    directory: Path,
    extensions: tuple[str, ...] = (".csv", ".xlsx", ".xls"),
) -> list[Path]:
    """Return sorted dataset file paths matching the given extensions."""
    if not directory.exists():
        return []
    normalized = tuple(ext.lower() for ext in extensions)
    return sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in normalized
    )


def is_blank(value: Any) -> bool:
    """Return True if value is None, NaN, or an empty/whitespace-only string."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    if isinstance(value, str) and value.strip() == "":
        return True
    return False


def format_currency(value: float | int | None, currency_symbol: str = "$") -> str:
    """Format a numeric amount as a human-readable currency string."""
    if value is None or pd.isna(value):
        return "N/A"
    return f"{currency_symbol}{float(value):,.2f}"


def format_percentage(value: float | int | None, decimals: int = 2) -> str:
    """Format a numeric percentage value (0-100 scale) for display."""
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):.{decimals}f}%"


def is_valid_email(email: Any) -> bool:
    """Validate an email string against standard email syntax."""
    if is_blank(email):
        return False
    return bool(EMAIL_REGEX.match(str(email).strip()))


def mask_email(email: Any) -> str:
    """Mask the local-part of an email address for privacy in directory tables."""
    if is_blank(email):
        return ""
    text = str(email).strip()
    if "@" not in text:
        return "***"
    local, domain = text.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    elif len(local) == 2:
        masked_local = f"{local[0]}*"
    else:
        masked_local = f"{local[:2]}{'*' * min(len(local) - 2, 5)}{local[-1]}"
    return f"{masked_local}@{domain}"


def mask_username(username: Any) -> str:
    """Mask a username so personal identifiers are not exposed publicly."""
    if is_blank(username):
        return ""
    text = str(username).strip()
    if len(text) <= 2:
        return "*" * len(text)
    if len(text) <= 4:
        return f"{text[0]}{'*' * (len(text) - 1)}"
    return f"{text[:2]}{'*' * min(len(text) - 3, 5)}{text[-1]}"


def mask_users_dataframe(users_df: pd.DataFrame) -> pd.DataFrame:
    """Return a privacy-safe copy of Users with UserName and Email masked."""
    if users_df is None or users_df.empty:
        return users_df.copy() if users_df is not None else pd.DataFrame()
    masked = users_df.copy()
    if "UserName" in masked.columns:
        masked["UserName"] = masked["UserName"].apply(mask_username)
    if "Email" in masked.columns:
        masked["Email"] = masked["Email"].apply(mask_email)
    return masked


def extract_email_domain(email: Any) -> str:
    """Extract lowercase email domain or 'Invalid / Missing' if malformed."""
    if not is_valid_email(email):
        return "Invalid / Missing"
    return str(email).strip().split("@", 1)[1].lower()


def categorize_age(age: Any) -> str:
    """
    Map numeric age into documented EduPro demographic buckets:
    - Under 18: age < 18
    - 18–25: 18 <= age <= 25
    - 26–35: 26 <= age <= 35
    - 36–45: 36 <= age <= 45
    - Above 45: age > 45
    """
    if is_blank(age):
        return "Unknown"
    try:
        numeric = float(age)
    except (TypeError, ValueError):
        return "Invalid"
    if numeric < 18:
        return "Under 18"
    if numeric <= 25:
        return "18–25"
    if numeric <= 35:
        return "26–35"
    if numeric <= 45:
        return "36–45"
    return "Above 45"


def generate_next_id(existing_ids: pd.Series | list[Any], prefix: str, width: int = 5) -> str:
    """Generate the next unique sequential ID using the given prefix and zero-padding."""
    max_num = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$", re.IGNORECASE)
    for val in existing_ids:
        if is_blank(val):
            continue
        match = pattern.match(str(val).strip())
        if match:
            max_num = max(max_num, int(match.group(1)))
    next_num = max_num + 1
    existing_set = {str(v).strip().upper() for v in existing_ids if not is_blank(v)}
    candidate = f"{prefix}{next_num:0{width}d}"
    while candidate.upper() in existing_set:
        next_num += 1
        candidate = f"{prefix}{next_num:0{width}d}"
    return candidate


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize a DataFrame to UTF-8 CSV bytes for download."""
    return df.to_csv(index=False).encode("utf-8")


def workbooks_to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Serialize a dictionary of DataFrames into an in-memory Excel (.xlsx) workbook."""
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_df = df.copy()
            safe_df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
            ws = writer.sheets[sheet_name[:31]]
            for col_idx, col_name in enumerate(safe_df.columns, start=1):
                col_series = safe_df[col_name].astype(str) if len(safe_df) > 0 else pd.Series(dtype=str)
                max_len = max([len(str(col_name))] + [len(x) for x in col_series.head(200)])
                ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = min(max_len + 4, 42)
    buffer.seek(0)
    return buffer.getvalue()
