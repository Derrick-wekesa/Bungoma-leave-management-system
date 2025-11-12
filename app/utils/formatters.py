from __future__ import annotations

from datetime import datetime, date
from typing import Any, Dict


def isoformat(dt: Any) -> str | None:
    if isinstance(dt, (datetime,)):
        return dt.isoformat()
    if isinstance(dt, (date,)):
        return dt.strftime("%Y-%m-%d")
    return None


def model_to_dict(obj: Any, exclude: set[str] | None = None) -> Dict[str, Any]:
    """Serialize a SQLAlchemy model into a dict (simple approach).

    This uses the object's __dict__ and filters private/relationship attributes.
    """
    exclude = exclude or set()
    data: Dict[str, Any] = {}
    for key, value in getattr(obj, "__dict__", {}).items():
        if key.startswith("_") or key in exclude:
            continue
        if hasattr(value, "isoformat"):
            try:
                data[key] = value.isoformat()
                continue
            except Exception:
                pass
        data[key] = value
    return data


