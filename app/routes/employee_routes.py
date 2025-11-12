# app/routes/employee_routes.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime

from app.extensions import db
from app.models.leave import LeaveRequest as Leave

employee_bp = Blueprint("employee", __name__, url_prefix="/employee")

# ------------------------
# APPLY FOR LEAVE
# ------------------------
@employee_bp.route("/leave/apply", methods=["POST"])
@jwt_required()
def apply_leave():
    user_id = get_jwt_identity()
    data = request.get_json()

    if not data or not data.get("start_date") or not data.get("end_date") or not data.get("leave_type"):
        return jsonify({"error": "Missing required fields"}), 400

    try:
        start_date = datetime.strptime(data["start_date"], "%Y-%m-%d").date()
        end_date = datetime.strptime(data["end_date"], "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400

    if end_date < start_date:
        return jsonify({"error": "End date cannot be before start date"}), 400

    leave = Leave(
        employee_id=user_id,
        leave_type=data["leave_type"],
        start_date=start_date,
        end_date=end_date,
        status="pending"
    )
    db.session.add(leave)
    db.session.commit()

    return jsonify({"msg": "Leave request submitted successfully", "leave_id": leave.id}), 201


# ------------------------
# CANCEL LEAVE REQUEST
# ------------------------
@employee_bp.route("/leave/cancel/<int:leave_id>", methods=["PUT"])
@jwt_required()
def cancel_leave(leave_id):
    user_id = get_jwt_identity()
    leave = Leave.query.filter_by(id=leave_id, employee_id=user_id).first()

    if not leave:
        return jsonify({"error": "Leave request not found"}), 404

    if leave.status != "pending":
        return jsonify({"error": "Only pending requests can be cancelled"}), 400

    leave.status = "cancelled"
    db.session.commit()

    return jsonify({"msg": "Leave request cancelled successfully"}), 200


# ------------------------
# VIEW  LEAVE REQUESTS
# ------------------------
@employee_bp.route("/leave", methods=["flaskGET"])
@jwt_required()
def view_leaves():
    user_id = get_jwt_identity()
    leaves = Leave.query.filter_by(employee_id=user_id).all()

    result = []
    for leave in leaves:
        result.append({
            "id": leave.id,
            "leave_type": leave.leave_type,
            "start_date": leave.start_date.strftime("%Y-%m-%d"),
            "end_date": leave.end_date.strftime("%Y-%m-%d"),
            "status": leave.status
        })

    return jsonify(result), 200
