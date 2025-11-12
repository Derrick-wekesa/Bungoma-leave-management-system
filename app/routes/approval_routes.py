from __future__ import annotations

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.services.leave_workflow_service import (
    hod_decision,
    clerk_recommendation,
    hr_final_decision,
)


approval_bp = Blueprint("approval", __name__, url_prefix="/api/approval")


def _current_user() -> tuple[int | None, str]:
    ident = get_jwt_identity()
    if isinstance(ident, dict):
        return ident.get("id"), (ident.get("role") or "").lower()
    return None, ""


def _require_role(role: str, actual_role: str) -> bool:
    return actual_role == role.lower()


@approval_bp.post("/hod/<int:leave_id>")
@jwt_required()
def hod_review(leave_id: int):
    user_id, role = _current_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    if not _require_role("hod", role):
        return jsonify({"error": "Forbidden"}), 403

    payload = request.get_json() or {}
    approve = bool(payload.get("approve", False))
    comments = (payload.get("comments") or "").strip() or None

    try:
        status, action = hod_decision(leave_id, user_id, approve, comments)
        return jsonify({"msg": "HOD decision recorded", "status": status, "action": action}), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@approval_bp.post("/clerk/<int:leave_id>")
@jwt_required()
def clerk_review(leave_id: int):
    user_id, role = _current_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    if not _require_role("clerk", role):
        return jsonify({"error": "Forbidden"}), 403

    payload = request.get_json() or {}
    recommended = bool(payload.get("recommended", False))
    comments = (payload.get("comments") or "").strip() or None

    try:
        status, action = clerk_recommendation(leave_id, user_id, recommended, comments)
        return jsonify({"msg": "Clerk recommendation recorded", "status": status, "action": action}), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


@approval_bp.post("/hr/<int:leave_id>")
@jwt_required()
def hr_review(leave_id: int):
    user_id, role = _current_user()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    if role not in {"hr", "hr admin", "hr_admin", "admin"}:
        return jsonify({"error": "Forbidden"}), 403

    payload = request.get_json() or {}
    approve = bool(payload.get("approve", False))
    comments = (payload.get("comments") or "").strip() or None

    try:
        status, action = hr_final_decision(leave_id, user_id, approve, comments)
        return jsonify({"msg": "HR decision recorded", "status": status, "action": action}), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 404


