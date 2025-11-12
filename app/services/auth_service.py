from __future__ import annotations

from datetime import timedelta
from typing import Any, Dict, Optional, Tuple

from flask import current_app
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
)
from werkzeug.security import generate_password_hash, check_password_hash
import bcrypt


def get_password_hash(raw_password: str) -> str:
    """Return a salted hash for the provided password.

    Uses Werkzeug's PBKDF2 implementation. Keep this here so routes/models
    can import without pulling in Flask contexts.
    """
    return generate_password_hash(raw_password)


def verify_password(raw_password: str, hashed_password: str) -> bool:
    """Verify a raw password against a stored hash."""
    if not hashed_password:
        return False

    # Support bcrypt hashes stored like $2b$...
    if isinstance(hashed_password, str) and hashed_password.startswith("$2"):
        try:
            return bcrypt.checkpw(raw_password.encode("utf-8"), hashed_password.encode("utf-8"))
        except Exception:
            return False

    # Default: Werkzeug PBKDF2 hashes
    try:
        return check_password_hash(hashed_password, raw_password)
    except Exception:
        # Fallback for legacy plaintext passwords
        return hashed_password == raw_password


def issue_tokens(identity_payload: Dict[str, Any]) -> Dict[str, str]:
    """Create access and refresh tokens for the given identity payload.

    The caller decides the payload shape (e.g., {"id": 1, "role": "admin"}).
    Expiry is configurable via app config `JWT_ACCESS_TOKEN_EXPIRES_HOURS`.
    """
    hours = 1
    try:
        hours = int(current_app.config.get("JWT_ACCESS_TOKEN_EXPIRES_HOURS", 1))
    except Exception:
        hours = 1

    access = create_access_token(identity=identity_payload, expires_delta=timedelta(hours=hours))
    refresh = create_refresh_token(identity=identity_payload)
    return {"access_token": access, "refresh_token": refresh}


def current_identity() -> Tuple[Optional[int], Optional[str]]:
    """Return (user_id, role) from the active JWT, if any.

    This is safe to call within a @jwt_required() protected route.
    """
    ident = get_jwt_identity()
    if isinstance(ident, dict):
        return ident.get("id"), (ident.get("role") or "").lower()
    return None, None


def is_admin_role(role: Optional[str]) -> bool:
    if not role:
        return False
    return role.lower() in {"admin", "administrator", "hr", "manager"}


