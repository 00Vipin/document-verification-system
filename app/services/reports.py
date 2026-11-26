"""Dashboard statistics and CSV export using Pandas."""
from datetime import datetime, timedelta

import pandas as pd

from .. import repository
from .validation import ATTENTION, INVALID, VALID


def _frame(owner_id) -> pd.DataFrame:
    return pd.DataFrame([dict(row) for row in repository.documents_for_report(owner_id)])


def dashboard_stats(owner_id, today: datetime | None = None) -> dict:
    today = today or datetime.now()
    months = [str(p) for p in pd.period_range(end=pd.Period(today, "M"), periods=6, freq="M")]
    stats = {"total": 0, "valid": 0, "attention": 0, "last_7_days": 0, "categories": {},
             "months": months, "monthly": [0] * len(months)}
    frame = _frame(owner_id)
    if frame.empty:
        return stats
    uploaded = pd.to_datetime(frame["uploaded_at"])
    per_month = uploaded.dt.strftime("%Y-%m").value_counts()
    stats.update(
        total=len(frame),
        valid=int((frame["validation_status"] == VALID).sum()),
        attention=int(frame["validation_status"].isin([ATTENTION, INVALID]).sum()),
        last_7_days=int((uploaded >= today - timedelta(days=7)).sum()),
        categories={k: int(v) for k, v in frame["category_name"].value_counts().items()},
        monthly=[int(per_month.get(month, 0)) for month in months],
    )
    return stats


def _safe_cell(value):
    """Stop spreadsheet programs from running a file name as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def export_csv(owner_id) -> str:
    columns = {"id": "Document ID", "user_id": "User ID", "owner": "Owner", "name": "Document Name",
               "doc_type": "Type", "category_name": "Category", "file_size": "Size (bytes)",
               "uploaded_at": "Upload Date", "stored_path": "File Location",
               "validation_status": "Validation Status", "remarks": "Remarks"}
    frame = _frame(owner_id)
    if frame.empty:
        frame = pd.DataFrame(columns=list(columns))
    frame = frame[list(columns)].rename(columns=columns)
    return frame.apply(lambda column: column.map(_safe_cell)).to_csv(index=False)
