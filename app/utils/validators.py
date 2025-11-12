from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, Iterable, Tuple


def parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def validate_leave_dates(start_date_str: str, end_date_str: str) -> Tuple[date, date]:
    """Validate date strings and ensure chronological order."""
    start = parse_date(start_date_str)
    end = parse_date(end_date_str)
    if end < start:
        raise ValueError("end_date cannot be before start_date")
    return start, end


def require_fields(payload: Dict[str, Any], fields: Iterable[str]) -> None:
    missing = [f for f in fields if not payload.get(f)]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")


def positive_int(value: Any, field_name: str) -> int:
    try:
        ivalue = int(value)
    except Exception:
        raise ValueError(f"{field_name} must be an integer")
    if ivalue <= 0:
        raise ValueError(f"{field_name} must be positive")
    return ivalue


