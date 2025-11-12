from __future__ import annotations

import random
import string
from typing import Dict, Optional, Tuple

from flask_jwt_extended import get_jwt_identity


def generate_reference(prefix: str = "LR", length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    token = ''.join(random.choice(alphabet) for _ in range(length))
    return f"{prefix}-{token}"


def extract_user_from_token() -> Tuple[Optional[int], Optional[str]]:
    ident = get_jwt_identity()
    if isinstance(ident, dict):
        return ident.get("id"), (ident.get("role") or "").lower()
    return None, None


