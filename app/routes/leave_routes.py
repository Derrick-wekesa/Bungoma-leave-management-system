from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.leavetype import LeaveType
from app.extensions import db


leave_bp = Blueprint("leave", __name__)


def _current_user_id_and_role():
    identity = get_jwt_identity()
    if isinstance(identity, dict):
        return identity.get("id"), (identity.get("role") or "").lower()
    return None, None


def _is_admin_role(role: str) -> bool:
    # System admin only
    return role in {"admin", "administrator"}


def _is_hr_or_admin_role(role: str) -> bool:
    # HR staff only (system admins excluded from leave management)
    return role in {"hr", "hr admin", "hr_admin"}


def _is_supervisor_role(role: str) -> bool:
    # Allow traditional supervisors and clerks to perform recommendation stage
    return role in {"supervisor", "manager", "department_head", "dept_head", "clerk"}


# ------------------------
# APPLY FOR LEAVE
# ------------------------
@leave_bp.post("/apply")
@jwt_required()
def apply_leave():
    user_id, _role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    payload = request.get_json() or {}
    leave_type_id = payload.get("leave_type_id")
    start_date_str = payload.get("start_date")
    end_date_str = payload.get("end_date")
    reason = (payload.get("reason") or "").strip()

    if not (leave_type_id and start_date_str and end_date_str and reason):
        return jsonify({"error": "leave_type_id, start_date, end_date, reason are required"}), 400

    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400

    if end_date < start_date:
        return jsonify({"error": "end_date cannot be before start_date"}), 400

    try:
        from app.models.leavetype import LeaveType
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    lt = LeaveType.query.get(leave_type_id)
    if not lt:
        return jsonify({"error": "leave_type not found"}), 404

    try:
        from app.models.user import User
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500
    u = User.query.get(user_id)
    has_member_dept = bool(getattr(u, "department_id", None)) if u else False
    # Allow department heads who have a headed department to submit
    has_head_dept = bool(getattr(u, "headed_department", None)) if u else False
    if not u or not (has_member_dept or has_head_dept):
        return jsonify({
            "error": "Department not assigned. Please contact administrator to be assigned to a department before applying.",
            "code": "missing_department"
        }), 400

    lr = LeaveRequest(
    applicant_id=user_id,
    leave_type_id=leave_type_id,
    start_date=start_date,
    end_date=end_date,
    reason=reason,
    status="pending",
    current_stage="department_head",
)

    db.session.add(lr)
    db.session.commit()

    return jsonify({"msg": "Leave request submitted", "id": lr.id}), 201


# ------------------------
# VIEW OWN LEAVE REQUESTS
# ------------------------
@leave_bp.get("/mine")
@jwt_required()
def my_leave_requests():
    user_id, _role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        from app.models.leave import LeaveRequest
        from app.models.leavetype import LeaveType
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    rows = (
        LeaveRequest.query
        .filter_by(applicant_id=user_id)
        .order_by(LeaveRequest.created_at.desc())
        .all()
    )
    return jsonify([
        {
            "id": r.id,
            "leave_type_id": r.leave_type_id,
            "leave_type": getattr(r.leave_type, "name", None),
            "start_date": r.start_date.strftime("%Y-%m-%d"),
            "end_date": r.end_date.strftime("%Y-%m-%d"),
            "reason": r.reason,
            "status": r.status,
            "supervisor_status": getattr(r, "supervisor_status", None),
            "hr_admin_status": getattr(r, "hr_admin_status", None),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]), 200


# ------------------------
# ADMIN: VIEW ALL LEAVE REQUESTS
# ------------------------
@leave_bp.get("/all")
@jwt_required()
def all_leave_requests():
    _user_id, role = _current_user_id_and_role()
    if not _user_id:
        return jsonify({"error": "Unauthorized"}), 401

    # Allow HR staff, system admin, and clerks to view all
    if not (_is_hr_or_admin_role(role) or role == "clerk"):
        return jsonify({"error": "Forbidden"}), 403

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    rows = (
        LeaveRequest.query
        .order_by(LeaveRequest.created_at.desc())
        .all()
    )
    return jsonify([
        {
            "id": r.id,
            "leave_type_id": r.leave_type_id,
            "leave_type": getattr(r.leave_type, "name", None),
            "start_date": r.start_date.strftime("%Y-%m-%d"),
            "end_date": r.end_date.strftime("%Y-%m-%d"),
            "reason": r.reason,
            "status": r.status,
            "supervisor_status": getattr(r, "supervisor_status", None),
            "hr_admin_status": getattr(r, "hr_admin_status", None),
            "created_at": r.created_at.isoformat(),
            "applicant_id": r.applicant_id,
            "applicant_name": getattr(r.applicant, "name", None),
        }
        for r in rows
    ]), 200


# ------------------------
# GET A LEAVE REQUEST (OWNER OR ADMIN)
# ------------------------
@leave_bp.get("/<int:leave_id>")
@jwt_required()
def get_leave(leave_id: int):
    user_id, role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    row = LeaveRequest.query.get(leave_id)
    if not row:
        return jsonify({"error": "Leave request not found"}), 404

    if row.applicant_id != user_id and not _is_admin_role(role):
        return jsonify({"error": "Forbidden"}), 403

    return jsonify({
        "id": row.id,
        "leave_type_id": row.leave_type_id,
        "leave_type": getattr(row.leave_type, "name", None),
        "start_date": row.start_date.strftime("%Y-%m-%d"),
        "end_date": row.end_date.strftime("%Y-%m-%d"),
        "reason": row.reason,
        "status": row.status,
        "supervisor_status": getattr(row, "supervisor_status", None),
        "hr_admin_status": getattr(row, "hr_admin_status", None),
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "applicant_id": row.applicant_id,
    }), 200


# ------------------------
# CANCEL OWN LEAVE REQUEST (IF PENDING)
# ------------------------
@leave_bp.put("/cancel/<int:leave_id>")
@jwt_required()
def cancel_leave(leave_id: int):
    user_id, _role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    row = LeaveRequest.query.filter_by(id=leave_id, applicant_id=user_id).first()
    if not row:
        return jsonify({"error": "Leave request not found"}), 404

    if row.status != "Pending":
        return jsonify({"error": "Only Pending requests can be cancelled"}), 400

    row.status = "Cancelled"
    db.session.commit()
    return jsonify({"msg": "Leave request cancelled"}), 200

#------------
#CLERK : RECOMMEND A LEAVE REQUEST
# ------------------------
@leave_bp.put("/recommend/<int:leave_id>")
@jwt_required()
def recommend_leave(leave_id: int):
    user_id, role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    # Optional: enforce supervisor role
    if not _is_supervisor_role(role):
        return jsonify({"error": "Forbidden"}), 403

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    row = LeaveRequest.query.get(leave_id)
    if not row:
        return jsonify({"error": "Leave request not found"}), 404

    # Only allow recommendation if still pending
    if getattr(row, "supervisor_status", "pending").lower() != "pending":
        return jsonify({"error": "Already recommended or rejected"}), 400

    row.supervisor_status = "recommended"
    db.session.commit()
    return jsonify({"message": "Leave recommended by supervisor."}), 200


#---------
# ADMIN: APPROVE A LEAVE REQUEST(after supervisor recommendation)
# ------------------------
@leave_bp.put("/hr_approve/<int:leave_id>")
@jwt_required()
def hr_approve_leave(leave_id: int):
    user_id, role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401
    # HR staff or system admin may approve
    if not _is_hr_or_admin_role(role):
        return jsonify({"error": "Forbidden"}), 403

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    row = LeaveRequest.query.get(leave_id)
    if not row:
        return jsonify({"error": "Leave request not found"}), 404

    # Only allow HR/Admin approval if supervisor has recommended
    if getattr(row, "supervisor_status", "pending").lower() != "recommended":
        return jsonify({"error": "Supervisor recommendation required before approval."}), 400
    if getattr(row, "hr_admin_status", "pending").lower() != "pending":
        return jsonify({"error": "Already approved or rejected"}), 400

    row.hr_admin_status = "approved"
    row.status = "Approved"  # Optionally update main status
    db.session.commit()
    return jsonify({"message": "Leave approved by HR/Admin."}), 200

# ------------------------
# ADMIN: REJECT A LEAVE REQUEST
# ------------------------
@leave_bp.put("/reject/<int:leave_id>")
@jwt_required()
def reject_leave(leave_id: int):
    approver_id, role = _current_user_id_and_role()
    if not approver_id:
        return jsonify({"error": "Unauthorized"}), 401
    # HR staff or system admin may reject
    if not _is_hr_or_admin_role(role):
        return jsonify({"error": "Forbidden"}), 403

    payload = request.get_json() or {}
    comments = (payload.get("comments") or "").strip()
    if not comments:
        return jsonify({"error": "comments are required to reject a request"}), 400

    try:
        from app.models.leave import LeaveRequest
        from app.models.approval_history import ApprovalHistory
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    row = LeaveRequest.query.get(leave_id)
    if not row:
        return jsonify({"error": "Leave request not found"}), 404
    if row.status not in {"Pending", "Approved"}:
        return jsonify({"error": "Only Pending/Approved requests can be rejected"}), 400

    row.status = "Rejected"
    db.session.add(ApprovalHistory(
        leave_request_id=leave_id,
        approver_id=approver_id,
        decision="Rejected",
        comments=comments
    ))
    db.session.commit()
    return jsonify({"msg": "Leave request rejected"}), 200


# ------------------------
# DELETE: CANCEL OWN LEAVE REQUEST (IF PENDING)
# ------------------------
@leave_bp.delete("/cancel/<int:leave_id>")
@jwt_required()
def delete_cancel_leave(leave_id: int):
    user_id, _role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    row = LeaveRequest.query.filter_by(id=leave_id, applicant_id=user_id).first()
    if not row:
        return jsonify({"error": "Leave request not found"}), 404

    if row.status != "Pending":
        return jsonify({"error": "Only Pending requests can be cancelled"}), 400

    row.status = "Cancelled"
    db.session.commit()
    return jsonify({"msg": "Leave request cancelled"}), 200


#---------------------
# GET ALL LEAVE TYPES
#---------------------
@leave_bp.get("/types")
@jwt_required()
def get_leave_types():
    from app.models.leavetype import LeaveType
    leave_types = LeaveType.query.all()
    return jsonify([
        {
            "id": lt.id,
            "name": lt.name,
            "description": lt.description,
            "max_days_allowed": lt.max_days_allowed
        }
        for lt in leave_types
    ]), 200


# ------------------------
# DEPARTMENT HEAD: VIEW LEAVE REQUESTS PENDING APPROVAL
# ------------------------
@leave_bp.get("/pending")
@jwt_required()
def get_pending_leaves_for_department_head():
    user_id, role = _current_user_id_and_role()
    if not user_id:
        return jsonify({"error": "Unauthorized"}), 401

    # Only department heads, supervisors, or managers can view these
    if not _is_supervisor_role(role):
        return jsonify({"error": "Forbidden"}), 403

    try:
        from app.models.user import User
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    # Get the department of the logged-in department head
    head_user = User.query.get(user_id)
    if not head_user or not getattr(head_user, "department_id", None):
        return jsonify({"error": "Department not assigned"}), 400

    #  Filter only pending leaves that are in the department head stage
    pending_leaves = (
        LeaveRequest.query.join(User)
        .filter(
            User.department_id == head_user.department_id,
            LeaveRequest.status == "pending",
            LeaveRequest.current_stage == "department_head"
        )
        .order_by(LeaveRequest.created_at.desc())
        .all()
    )

    return jsonify([
        {
            "id": lr.id,
            "applicant_name": getattr(lr.applicant, "name", None),
            "leave_type": getattr(lr.leave_type, "name", None),
            "start_date": lr.start_date.strftime("%Y-%m-%d"),
            "end_date": lr.end_date.strftime("%Y-%m-%d"),
            "reason": lr.reason,
            "status": lr.status,
            "created_at": lr.created_at.isoformat()
        }
        for lr in pending_leaves
    ]), 200
