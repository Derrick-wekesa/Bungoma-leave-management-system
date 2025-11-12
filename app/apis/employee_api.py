from datetime import date
from flask_restx import Namespace, Resource
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db

employees_ns = Namespace('employees', description='Employee leave status endpoints')


def _current_user_id_and_role():
    identity = get_jwt_identity()
    if isinstance(identity, dict):
        raw = (identity.get('role') or '')
        role = raw.strip().lower().replace(' ', '_').replace('-', '_')
        return identity.get('id'), role
    return None, None


def _is_hr_or_admin(role: str) -> bool:
    r = (role or '').strip().lower().replace(' ', '_').replace('-', '_')
    return r in {'hr', 'hr_admin', 'hr_admins', 'hradmin', 'administrator', 'admin'}


@employees_ns.route('/leave-status')
class EmployeesLeaveStatus(Resource):
    @jwt_required()
    def get(self):
        user_id, role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not (_is_hr_or_admin(role) or role == 'clerk'):
            return {'error': 'Forbidden'}, 403
        try:
            from app.models.user import User
            from app.models.leave import LeaveRequest
            from app.models.department import Department
            from app.models.leavetype import LeaveType
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500

        today = date.today()

        # Employees currently on leave (Approved and active today)
        active_rows = (
            db.session.query(LeaveRequest, User, Department, LeaveType)
            .join(User, LeaveRequest.applicant_id == User.id)
            .join(LeaveType, LeaveRequest.leave_type_id == LeaveType.id)
            .outerjoin(Department, User.department_id == Department.id)
            .filter(
                db.func.lower(db.func.trim(LeaveRequest.status)) == 'approved',
                LeaveRequest.start_date <= today,
                LeaveRequest.end_date >= today,
            )
            .all()
        )
        on_leave = [
            {
                'employee_name': u.name,
                'department': getattr(d, 'name', None) or 'N/A',
                'leave_type': getattr(lt, 'name', None),
                'start_date': lr.start_date.strftime('%Y-%m-%d'),
                'end_date': lr.end_date.strftime('%Y-%m-%d'),
                'employee_id': u.id,
            }
            for (lr, u, d, lt) in active_rows
        ]
        on_leave_ids = {row['employee_id'] for row in on_leave}

        # Employees not on leave (role=employee) without an approved overlapping leave today
        employees = (
            db.session.query(User, Department)
            .outerjoin(Department, User.department_id == Department.id)
            .filter(User.role.in_(['employee']))
            .all()
        )
        not_on_leave = [
            {
                'employee_name': u.name,
                'department': getattr(d, 'name', None) or 'N/A',
                'employee_id': u.id,
            }
            for (u, d) in employees
            if u.id not in on_leave_ids
        ]

        # Drop employee_id in final payload for cleanliness
        for r in on_leave:
            r.pop('employee_id', None)
        for r in not_on_leave:
            r.pop('employee_id', None)

        return {
            'on_leave': on_leave,
            'not_on_leave': not_on_leave,
        }, 200
