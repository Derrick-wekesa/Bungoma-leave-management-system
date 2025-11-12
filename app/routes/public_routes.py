from flask import Blueprint, jsonify

from app.extensions import db


public_bp = Blueprint("public", __name__)


@public_bp.get("/summary")
def summary():
    try:
        from app.models.user import User
        from app.models.leavetype import LeaveType
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    users = db.session.query(User).count()
    leave_types = db.session.query(LeaveType).count()
    requests_total = db.session.query(LeaveRequest).count()
    pending = db.session.query(LeaveRequest).filter_by(status="Pending").count()

    return jsonify({
        "users": users,
        "leave_types": leave_types,
        "leave_requests": requests_total,
        "pending_requests": pending,
    }), 200


