from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db


admin_bp = Blueprint("admin", __name__)


def _is_admin(identity) -> bool:
    if not identity:
        return False
    from app.models.user import User
    if isinstance(identity, int):
        user = User.query.get(identity)
        return user and str(user.role).lower() in {"admin", "administrator"}
    if isinstance(identity, dict):
        return str(identity.get("role", "")).lower() in {"admin", "administrator"}
    return False        
    # identity can be an int (legacy) or dict {id, role}
    #if isinstance(identity, dict):
        #return str(identity.get("role", "")).lower() in {"admin", "administrator"}

    #return False


def _require_admin():
    identity = get_jwt_identity()
    if not _is_admin(identity):
        return jsonify({"error": "Admin privileges required"}), 403
    return None


# ------------------------
# USERS MANAGEMENT
# ------------------------
@admin_bp.post("/users")
@jwt_required()
def create_user():
    guard = _require_admin()
    if guard is not None:
        return guard

    payload = request.get_json() or {}
    name = (payload.get("name") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""
    role = (payload.get("role") or "employee").strip()
    department_id = payload.get("department_id")

    if not (name and email and password):
        return jsonify({"error": "name, email and password are required"}), 400

    try:
        from app.models.user import User
    except Exception as exc:
        return jsonify({"error": "User model not available", "detail": str(exc)}), 500

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already exists"}), 400

    user = User(name=name, email=email, role=role)
    if hasattr(user, "set_password"):
        user.set_password(password)
    else:
        user.password = password
    if department_id is not None:
        try:
            user.department_id = int(department_id) if str(department_id).strip() != "" else None
        except Exception:
            user.department_id = None

    db.session.add(user)
    db.session.commit()

    return jsonify({
        "msg": "User created",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "department_id": getattr(user, "department_id", None)
        }
    }), 201

@admin_bp.get("/users")
@jwt_required()
def list_users():
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.user import User
    except Exception as exc:
        return jsonify({"error": "User model not available", "detail": str(exc)}), 500

    # Optional filters: q (name/email contains), role (exact match)
    q = (request.args.get("q") or "").strip().lower()
    role = (request.args.get("role") or "").strip().lower()

    query = User.query
    if q:
        from sqlalchemy import or_, func
        query = query.filter(
            or_(func.lower(User.name).like(f"%{q}%"), func.lower(User.email).like(f"%{q}%"))
        )
    if role:
        from sqlalchemy import func
        query = query.filter(func.lower(User.role) == role)

        
  # Pagination can be added later if needed in case we have more than 100 users

    users = query.order_by(User.id.asc()).all()
    return jsonify([
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "department_id": getattr(u, "department_id", None),
            "department_name": getattr(getattr(u, "department", None), "name", None),
        }
        for u in users
    ]), 200


@admin_bp.put("/users/<int:user_id>/role")
@jwt_required()
def update_user_role(user_id: int):
    guard = _require_admin()
    if guard is not None:
        return guard

    payload = request.get_json() or {}
    new_role = (payload.get("role") or "").strip()
    if not new_role:
        return jsonify({"error": "role is required"}), 400

    try:
        from app.models.user import User
    except Exception as exc:
        return jsonify({"error": "User model not available", "detail": str(exc)}), 500

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    user.role = new_role
    db.session.commit()
    return jsonify({"msg": "Role updated", "user": {"id": user.id, "role": user.role}}), 200


@admin_bp.put("/users/<int:user_id>")
@jwt_required()
def update_user(user_id: int):
    guard = _require_admin()
    if guard is not None:
        return guard

    payload = request.get_json() or {}
    name = (payload.get("name") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    role = (payload.get("role") or "").strip()
    new_password = payload.get("password") or None
    department_id = payload.get("department_id")

    try:
        from app.models.user import User
    except Exception as exc:
        return jsonify({"error": "User model not available", "detail": str(exc)}), 500

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    if email and email != user.email:
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "Email already exists"}), 400
        user.email = email
    if name:
        user.name = name
    if role:
        user.role = role
    if new_password:
        if hasattr(user, "set_password"):
            user.set_password(new_password)
        else:
            user.password = new_password
    if department_id is not None:
        try:
            user.department_id = int(department_id) if str(department_id).strip() != "" else None
        except Exception:
            user.department_id = None

    db.session.commit()
    return jsonify({
        "msg": "User updated",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "department_id": getattr(user, "department_id", None)
        }
    }), 200


@admin_bp.delete("/users/<int:user_id>")
@jwt_required()
def delete_user(user_id: int):
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.user import User
    except Exception as exc:
        return jsonify({"error": "User model not available", "detail": str(exc)}), 500

    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    db.session.delete(user)
    db.session.commit()
    return jsonify({"msg": "User deleted"}), 200


# ------------------------
# DEPARTMENTS MANAGEMENT
# ------------------------
@admin_bp.post("/departments")
@jwt_required()
def create_department():
    guard = _require_admin()
    if guard is not None:
        return guard

    payload = request.get_json() or {}
    name = (payload.get("name") or "").strip()
    description = (payload.get("description") or "").strip() or None
    if not name:
        return jsonify({"error": "name is required"}), 400

    try:
        from app.models.department import Department
    except Exception as exc:
        return jsonify({"error": "Department model not available", "detail": str(exc)}), 500

    if Department.query.filter(db.func.lower(Department.name) == name.lower()).first():
        return jsonify({"error": "Department already exists"}), 400

    dept = Department(name=name, description=description)
    db.session.add(dept)
    db.session.commit()
    return jsonify({"msg": "Department created", "id": dept.id}), 201


@admin_bp.get("/departments")
@jwt_required()
def list_departments():
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.department import Department
    except Exception as exc:
        return jsonify({"error": "Department model not available", "detail": str(exc)}), 500

    rows = Department.query.order_by(Department.name.asc()).all()
    return jsonify([
        {"id": r.id, "name": r.name, "description": getattr(r, "description", None)}
        for r in rows
    ]), 200


@admin_bp.delete("/departments/<int:dept_id>")
@jwt_required()
def delete_department(dept_id: int):
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.department import Department
    except Exception as exc:
        return jsonify({"error": "Department model not available", "detail": str(exc)}), 500

    dept = Department.query.get(dept_id)
    if not dept:
        return jsonify({"error": "Department not found"}), 404
    db.session.delete(dept)
    db.session.commit()
    return jsonify({"msg": "Department deleted"}), 200


# ------------------------
# LEAVE TYPES MANAGEMENT
# ------------------------
@admin_bp.post("/leave-types")
@jwt_required()
def create_leave_type():
    guard = _require_admin()
    if guard is not None:
        return guard

    payload = request.get_json() or {}
    name = (payload.get("name") or "").strip()
    description = (payload.get("description") or "").strip() or None
    max_days_allowed = payload.get("max_days_allowed")

    if not name:
        return jsonify({"error": "name is required"}), 400

    try:
        from app.models.leavetype import LeaveType
    except Exception as exc:
        return jsonify({"error": "LeaveType model not available", "detail": str(exc)}), 500

    if LeaveType.query.filter(db.func.lower(LeaveType.name) == name.lower()).first():
        return jsonify({"error": "Leave type already exists"}), 400

    lt = LeaveType(name=name, description=description, max_days_allowed=max_days_allowed or 90)
    db.session.add(lt)
    db.session.commit()
    return jsonify({"msg": "Leave type created", "id": lt.id}), 201


@admin_bp.get("/leave-types")
@jwt_required()
def list_leave_types():
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.leavetype import LeaveType
    except Exception as exc:
        return jsonify({"error": "LeaveType model not available", "detail": str(exc)}), 500

    rows = LeaveType.query.order_by(LeaveType.name.asc()).all()
    return jsonify([
        {
            "id": r.id,
            "name": r.name,
            "description": getattr(r, "description", None),
            "max_days_allowed": getattr(r, "max_days_allowed", None),
        }
        for r in rows
    ]), 200


@admin_bp.delete("/leave-types/<int:type_id>")
@jwt_required()
def delete_leave_type(type_id: int):
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.leavetype import LeaveType
    except Exception as exc:
        return jsonify({"error": "LeaveType model not available", "detail": str(exc)}), 500

    lt = LeaveType.query.get(type_id)
    if not lt:
        return jsonify({"error": "Leave type not found"}), 404
    db.session.delete(lt)
    db.session.commit()
    return jsonify({"msg": "Leave type deleted"}), 200

#------------


#----------

admin_bp


# ------------------------
# LEAVE REQUESTS REVIEW (ADMIN)
# ------------------------
@admin_bp.get("/leave-requests")
@jwt_required()
def list_all_leave_requests():
    guard = _require_admin()
    if guard is not None:
        return guard

    try:
        from app.models.leave import LeaveRequest
    except Exception as exc:
        return jsonify({"error": "LeaveRequest model not available", "detail": str(exc)}), 500

    rows = LeaveRequest.query.order_by(LeaveRequest.created_at.desc()).all()
    return jsonify([
        {
            "id": r.id,
            "applicant_id": r.applicant_id,
            "applicant_name": getattr(r.applicant, "name", None),
            "leave_type_id": r.leave_type_id,
            "leave_type": getattr(r.leave_type, "name", None),
            "start_date": r.start_date.strftime("%Y-%m-%d"),
            "end_date": r.end_date.strftime("%Y-%m-%d"),
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]), 200


#this is the endpoint i will use to requests return when status is pending
#modify the query to only return this
#copy the same endpoint but now change the role to department head from admin so that each departmental head can only see their department requests.


@admin_bp.post("/leave-requests/<int:leave_id>/decision")
@jwt_required()
def decide_leave_request(leave_id: int):
    guard = _require_admin()
    if guard is not None:
        return guard

    payload = request.get_json() or {}
    decision = (payload.get("decision") or "").strip().capitalize()
    comments = (payload.get("comments") or "").strip() or None

    if decision not in {"Approved", "Rejected"}:
        return jsonify({"error": "decision must be 'Approved' or 'Rejected'"}), 400

    try:
        from app.models.leave import LeaveRequest
        from app.models.approval_history import ApprovalHistory
    except Exception as exc:
        return jsonify({"error": "Models not available", "detail": str(exc)}), 500

    lr = LeaveRequest.query.get(leave_id)
    if not lr:
        return jsonify({"error": "Leave request not found"}), 404

    if lr.status not in {"Pending"}:
        return jsonify({"error": "Only Pending requests can be decided"}), 400

    # Update leave request status
    lr.status = decision

    # Record approval history
    admin_identity = get_jwt_identity()
    approver_id = admin_identity.get("id") if isinstance(admin_identity, dict) else None
    history = ApprovalHistory(
        leave_request_id=lr.id,
        approver_id=approver_id,
        decision=decision,
        comments=comments,
    )
    db.session.add(history)
    db.session.commit()

    return jsonify({"msg": f"Leave request {decision.lower()}"}), 200


