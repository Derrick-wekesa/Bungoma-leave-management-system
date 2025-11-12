from __future__ import annotations

from datetime import timedelta
from functools import wraps
from typing import Any, Callable, Dict, Iterable, Optional

from flask import jsonify
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
)


def generate_tokens(identity: Dict[str, Any], hours: int = 1) -> Dict[str, str]:
    """Generate access and refresh JWTs for a given identity payload."""
    return {
        "access_token": create_access_token(identity=identity, expires_delta=timedelta(hours=hours)),
        "refresh_token": create_refresh_token(identity=identity),
    }


def current_identity() -> Dict[str, Any]:
    ident = get_jwt_identity()
    return ident if isinstance(ident, dict) else {}


def role_required(allowed_roles: Iterable[str]) -> Callable:
    """Decorator enforcing that the current JWT has one of the allowed roles."""
    allowed = {r.lower() for r in allowed_roles}

    def decorator(fn: Callable):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            ident = current_identity()
            role = (ident.get("role") or "").lower()
            if role not in allowed:
                return jsonify({"error": "Forbidden"}), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator


