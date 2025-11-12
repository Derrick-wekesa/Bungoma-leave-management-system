from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db

admin_ns = Namespace('admin', description='Admin management endpoints')

# Models (concise)
user_create_model = admin_ns.model('AdminCreateUser', {
    'name': fields.String(required=True),
    'email': fields.String(required=True),
    'password': fields.String(required=True),
    'role': fields.String(required=False),
    'department_id': fields.Integer(required=False, nullable=True),
})

user_update_role_model = admin_ns.model('AdminUpdateUserRole', {
    'role': fields.String(required=True),
})

user_update_model = admin_ns.model('AdminUpdateUser', {
    'name': fields.String,
    'email': fields.String,
    'password': fields.String,
    'role': fields.String,
    'department_id': fields.Integer,
})

dept_create_model = admin_ns.model('CreateDepartment', {
    'name': fields.String(required=True),
    'description': fields.String,
})

leave_type_create_model = admin_ns.model('CreateLeaveType', {
    'name': fields.String(required=True),
    'description': fields.String,
    'max_days_allowed': fields.Integer,
})

leave_decision_model = admin_ns.model('LeaveDecision', {
    'decision': fields.String(enum=['Approved', 'Rejected'], required=True),
    'comments': fields.String,
})


def _is_admin(identity) -> bool:
    if not identity:
        return False
    from app.models.user import User
    if isinstance(identity, int):
        user = User.query.get(identity)
        return bool(user and str(user.role).lower() in {"admin", "administrator", "system_admin", "system admin"})
    if isinstance(identity, dict):
        return str(identity.get("role", "")).lower() in {"admin", "administrator", "system_admin", "system admin"}
    return False


def _require_admin():
    identity = get_jwt_identity()
    if not _is_admin(identity):
        return {"error": "Admin privileges required"}, 403
    return None


def _is_system_admin(identity) -> bool:
    """Return True only for the 'system admin' role variants."""
    try:
        role = None
        if isinstance(identity, dict):
            role = str(identity.get("role", "")).lower()
        elif isinstance(identity, int):
            from app.models.user import User
            u = User.query.get(identity)
            role = str(getattr(u, 'role', '')).lower() if u else None
        return role in {"system_admin", "system admin"}
    except Exception:
        return False


# Users
@admin_ns.route('/users')
class Users(Resource):
    @jwt_required()
    @admin_ns.expect(user_create_model, validate=False)
    def post(self):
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
            return {"error": "name, email and password are required"}, 400
        from app.models.user import User
        if User.query.filter_by(email=email).first():
            return {"error": "Email already exists"}, 400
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
        return {"msg": "User created", "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "department_id": getattr(user, "department_id", None)}}, 201

    @jwt_required()
    def get(self):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.user import User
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
        users = query.order_by(User.id.asc()).all()
        return [
            {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
             "department_id": getattr(u, "department_id", None),
             "department_name": getattr(getattr(u, "department", None), "name", None)}
            for u in users
        ], 200


@admin_ns.route('/users/<int:user_id>/role')
class UpdateUserRole(Resource):
    @jwt_required()
    @admin_ns.expect(user_update_role_model, validate=True)
    def put(self, user_id: int):
        guard = _require_admin()
        if guard is not None:
            return guard
        payload = request.get_json() or {}
        new_role = (payload.get("role") or "").strip()
        if not new_role:
            return {"error": "role is required"}, 400
        from app.models.user import User
        user = User.query.get(user_id)
        if not user:
            return {"error": "User not found"}, 404
        user.role = new_role
        db.session.commit()
        return {"msg": "Role updated", "user": {"id": user.id, "role": user.role}}, 200


@admin_ns.route('/users/<int:user_id>')
class UpdateUser(Resource):
    @jwt_required()
    @admin_ns.expect(user_update_model, validate=False)
    def put(self, user_id: int):
        guard = _require_admin()
        if guard is not None:
            return guard
        payload = request.get_json() or {}
        name = (payload.get("name") or "").strip()
        email = (payload.get("email") or "").strip().lower()
        role = (payload.get("role") or "").strip()
        new_password = payload.get("password") or None
        department_id = payload.get("department_id")
        from app.models.user import User
        user = User.query.get(user_id)
        if not user:
            return {"error": "User not found"}, 404
        if email and email != user.email:
            if User.query.filter_by(email=email).first():
                return {"error": "Email already exists"}, 400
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
        return {"msg": "User updated", "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "department_id": getattr(user, "department_id", None)}}, 200

    @jwt_required()
    def delete(self, user_id: int):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.user import User
        user = User.query.get(user_id)
        if not user:
            return {"error": "User not found"}, 404
        db.session.delete(user)
        db.session.commit()
        return {"msg": "User deleted"}, 200


# Departments
@admin_ns.route('/departments')
class Departments(Resource):
    @jwt_required()
    @admin_ns.expect(dept_create_model, validate=True)
    def post(self):
        guard = _require_admin()
        if guard is not None:
            return guard
        payload = request.get_json() or {}
        name = (payload.get("name") or "").strip()
        description = (payload.get("description") or "").strip() or None
        if not name:
            return {"error": "name is required"}, 400
        from app.models.department import Department
        if Department.query.filter(db.func.lower(Department.name) == name.lower()).first():
            return {"error": "Department already exists"}, 400
        dept = Department(name=name, description=description)
        db.session.add(dept)
        db.session.commit()
        return {"msg": "Department created", "id": dept.id}, 201

    @jwt_required()
    def get(self):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.department import Department
        rows = Department.query.order_by(Department.name.asc()).all()
        return [{"id": d.id, "name": d.name, "description": d.description} for d in rows], 200
        return [{"id": r.id, "name": r.name, "description": getattr(r, "description", None)} for r in rows], 200


@admin_ns.route('/departments-paged')
class DepartmentsPaged(Resource):
    @jwt_required()
    def get(self):
        identity = get_jwt_identity()
        if not _is_admin(identity):
            return {"error": "Admin privileges required"}, 403
        from app.models.department import Department
        from app.models.user import User
        from sqlalchemy import func, or_

        # Params
        q = (request.args.get('q') or '').strip().lower()
        try:
            page = int(request.args.get('page', 1) or 1)
        except Exception:
            page = 1
        try:
            per_page = int(request.args.get('per_page', 10) or 10)
        except Exception:
            per_page = 10
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 10
        if per_page > 100:
            per_page = 100

        base = (
            db.session.query(
                Department.id,
                Department.name,
                Department.description,
                func.count(User.id).label('employee_count')
            )
            .outerjoin(User, User.department_id == Department.id)
        )
        if q:
            base = base.filter(or_(
                func.lower(Department.name).like(f"%{q}%"),
                func.lower(Department.description).like(f"%{q}%")
            ))

        base = base.group_by(Department.id, Department.name, Department.description).order_by(Department.name.asc())

        # Total distinct departments
        total_q = db.session.query(func.count(func.distinct(Department.id))).outerjoin(User, User.department_id == Department.id)
        if q:
            total_q = total_q.filter(or_(
                func.lower(Department.name).like(f"%{q}%"),
                func.lower(Department.description).like(f"%{q}%")
            ))
        total = int(total_q.scalar() or 0)
        items = base.offset((page - 1) * per_page).limit(per_page).all()
        payload = {
            "items": [
                {
                    "id": i.id,
                    "name": i.name,
                    "description": i.description,
                    "employee_count": int(getattr(i, 'employee_count', 0) or 0),
                } for i in items
            ],
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": (total + per_page - 1) // per_page,
        }
        return payload, 200


@admin_ns.route('/departments/<int:dept_id>')
class DepartmentItem(Resource):
    @jwt_required()
    def delete(self, dept_id: int):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.department import Department
        dept = Department.query.get(dept_id)
        if not dept:
            return {"error": "Department not found"}, 404
        db.session.delete(dept)
        db.session.commit()
        return {"msg": "Department deleted"}, 200


# Leave Types
@admin_ns.route('/leave-types')
class LeaveTypes(Resource):
    @jwt_required()
    @admin_ns.expect(leave_type_create_model, validate=True)
    def post(self):
        guard = _require_admin()
        if guard is not None:
            return guard
        payload = request.get_json() or {}
        name = (payload.get("name") or "").strip()
        description = (payload.get("description") or "").strip() or None
        max_days_allowed = payload.get("max_days_allowed")
        if not name:
            return {"error": "name is required"}, 400
        from app.models.leavetype import LeaveType
        if LeaveType.query.filter(db.func.lower(LeaveType.name) == name.lower()).first():
            return {"error": "Leave type already exists"}, 400
        lt = LeaveType(name=name, description=description, max_days_allowed=max_days_allowed or 90)
        db.session.add(lt)
        db.session.commit()
        return {"msg": "Leave type created", "id": lt.id}, 201

    @jwt_required()
    def get(self):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.leavetype import LeaveType
        rows = LeaveType.query.order_by(LeaveType.name.asc()).all()
        return [{"id": r.id, "name": r.name, "description": getattr(r, "description", None), "max_days_allowed": getattr(r, "max_days_allowed", None)} for r in rows], 200


@admin_ns.route('/leave-types/<int:type_id>')
class LeaveTypeItem(Resource):
    @jwt_required()
    def delete(self, type_id: int):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.leavetype import LeaveType
        lt = LeaveType.query.get(type_id)
        if not lt:
            return {"error": "Leave type not found"}, 404
        db.session.delete(lt)
        db.session.commit()
        return {"msg": "Leave type deleted"}, 200


# Leave requests (review)
@admin_ns.route('/leave-requests')
class LeaveRequests(Resource):
    @jwt_required()
    def get(self):
        guard = _require_admin()
        if guard is not None:
            return guard
        from app.models.leave import LeaveRequest
        rows = LeaveRequest.query.order_by(LeaveRequest.created_at.desc()).all()
        return [
            {
                'id': r.id,
                'applicant_id': r.applicant_id,
                'applicant_name': getattr(r.applicant, 'name', None),
                'leave_type_id': r.leave_type_id,
                'leave_type': getattr(r.leave_type, 'name', None),
                'start_date': r.start_date.strftime('%Y-%m-%d'),
                'end_date': r.end_date.strftime('%Y-%m-%d'),
                'status': r.status,
                'created_at': r.created_at.isoformat(),
            }
            for r in rows
        ], 200


@admin_ns.route('/leave-requests/<int:leave_id>/decision')
class LeaveDecision(Resource):
    @jwt_required()
    @admin_ns.expect(leave_decision_model, validate=True)
    def post(self, leave_id: int):
        guard = _require_admin()
        if guard is not None:
            return guard
        payload = request.get_json() or {}
        decision = (payload.get('decision') or '').strip().capitalize()
        comments = (payload.get('comments') or '').strip() or None
        if decision not in {'Approved', 'Rejected'}:
            return {'error': "decision must be 'Approved' or 'Rejected'"}, 400
        from app.models.leave import LeaveRequest
        from app.models.approval_history import ApprovalHistory
        lr = LeaveRequest.query.get(leave_id)
        if not lr:
            return {'error': 'Leave request not found'}, 404
        if lr.status not in {'Pending'}:
            return {'error': 'Only Pending requests can be decided'}, 400
        lr.status = decision
        admin_identity = get_jwt_identity()
        approver_id = admin_identity.get('id') if isinstance(admin_identity, dict) else None
        history = ApprovalHistory(
            leave_request_id=lr.id,
            approver_id=approver_id,
            decision=decision,
            comments=comments,
        )
        db.session.add(history)
        db.session.commit()
        return {'msg': f'Leave request {decision.lower()}'}, 200
