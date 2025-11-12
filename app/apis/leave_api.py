from datetime import datetime
from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
import logging
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError

leave_ns = Namespace('leave', description='Leave management endpoints')
logger = logging.getLogger(__name__)

# Basic models for documentation (kept minimal)
leave_apply_model = leave_ns.model('LeaveApplyRequest', {
    'leave_type_id': fields.Integer(required=True),
    'start_date': fields.String(required=True, description='YYYY-MM-DD'),
    'end_date': fields.String(required=True, description='YYYY-MM-DD'),
    'reason': fields.String(required=True)
})

leave_item_model = leave_ns.model('LeaveItem', {
    'id': fields.Integer,
    'leave_type_id': fields.Integer,
    'leave_type': fields.String,
    'start_date': fields.String,
    'end_date': fields.String,
    'reason': fields.String,
    'status': fields.String,
})


def _current_user_id_and_role():
    identity = get_jwt_identity()
    user_id = None
    if isinstance(identity, dict):
        user_id = identity.get('id')
    elif isinstance(identity, int):
        user_id = identity

    role = None
    if user_id:
        try:
            # Resolve the authoritative role from the database to avoid stale JWT role values
            from app.models.user import User
            u = User.query.get(user_id)
            if u and getattr(u, 'role', None):
                raw = u.role
                role = raw.strip().lower().replace(' ', '_').replace('-', '_')
        except Exception:
            # Non-fatal: fall back to JWT role below
            pass

    # Fallback to role embedded in the token if DB lookup failed
    if role is None and isinstance(identity, dict):
        raw = (identity.get('role') or '')
        role = raw.strip().lower().replace(' ', '_').replace('-', '_')

    return user_id, role


def _is_admin_role(role: str) -> bool:
    return role in {'admin', 'administrator'}


def _is_hr_or_admin_role(role: str) -> bool:
    return role in {'hr', 'hr admin', 'hr_admin'}


def _is_supervisor_role(role: str) -> bool:
    r = (role or '').strip().lower().replace(' ', '_').replace('-', '_')
    return r in {'supervisor', 'manager', 'department_head', 'dept_head'}


def _is_clerk_role(role: str) -> bool:
    r = (role or '').strip().lower().replace(' ', '_').replace('-', '_')
    return r == 'clerk'


@leave_ns.route('/apply')
class ApplyLeave(Resource):
    @jwt_required()
    @leave_ns.expect(leave_apply_model, validate=True)
    @leave_ns.response(201, 'Created')
    def post(self):
        user_id, _role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401

        payload = request.get_json() or {}
        leave_type_id = payload.get('leave_type_id')
        start_date_str = payload.get('start_date')
        end_date_str = payload.get('end_date')
        reason = (payload.get('reason') or '').strip()

        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except Exception:
            return {'error': 'Invalid date format. Use YYYY-MM-DD'}, 400
        if end_date < start_date:
            return {'error': 'end_date cannot be before start_date'}, 400

        try:
            from app.models.leavetype import LeaveType
            from app.models.leave import LeaveRequest
            from app.models.user import User
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500

        app_user = User.query.get(user_id)
        if not app_user or not getattr(app_user, 'department_id', None):
            return {'error': 'User must be assigned to a department before applying'}, 400

        lt = LeaveType.query.get(leave_type_id)
        if not lt:
            return {'error': 'leave_type not found'}, 404

        lr = LeaveRequest(
            applicant_id=user_id,
            leave_type_id=leave_type_id,
            start_date=start_date,
            end_date=end_date,
            reason=reason,
            status='Pending',
            current_stage='department_head',
        )
        db.session.add(lr)
        db.session.commit()
        try:
            logger.info(f"leave.apply created id=%s user_id=%s dept=%s", lr.id, user_id, getattr(app_user, 'department_id', None))
        except Exception:
            pass
        return {'msg': 'Leave request submitted', 'id': lr.id}, 201


@leave_ns.route('/mine')
class MyLeaves(Resource):
    @jwt_required()
    @leave_ns.marshal_list_with(leave_item_model, code=200)
    def get(self):
        user_id, _role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        try:
            from app.models.leave import LeaveRequest
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        rows = (
            LeaveRequest.query
            .filter_by(applicant_id=user_id)
            .order_by(LeaveRequest.created_at.desc())
            .all()
        )
        return [
            {
                'id': r.id,
                'leave_type_id': r.leave_type_id,
                'leave_type': getattr(r.leave_type, 'name', None),
                'start_date': r.start_date.strftime('%Y-%m-%d'),
                'end_date': r.end_date.strftime('%Y-%m-%d'),
                'reason': r.reason,
                'status': r.status,
            }
            for r in rows
        ], 200


@leave_ns.route('/all')
class AllLeaves(Resource):
    @jwt_required()
    def get(self):
        _user_id, role = _current_user_id_and_role()
        if not _user_id:
            return {'error': 'Unauthorized'}, 401
        if not (_is_hr_or_admin_role(role) or role == 'clerk'):
            return {'error': 'Forbidden'}, 403
        try:
            from app.models.leave import LeaveRequest
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        # If table does not exist yet (migrations pending), return empty list
        try:
            insp = inspect(db.engine)
            tables = set(insp.get_table_names())
            if 'leave_requests' not in tables:
                return [], 200
        except Exception:
            # Non-fatal: continue and let the query raise a descriptive error below
            pass

        try:
            # Use created_at if present, otherwise fall back to id
            try:
                cols = {c['name'] for c in inspect(db.engine).get_columns('leave_requests')}
            except Exception:
                cols = set()
            order_attr = LeaveRequest.created_at if 'created_at' in cols else LeaveRequest.id
            rows = LeaveRequest.query.order_by(order_attr.desc()).all()
            payload = [
                (r.to_dict(include_names=True) if hasattr(r, 'to_dict') else {
                    'id': r.id,
                    'leave_type_id': r.leave_type_id,
                    'leave_type': getattr(r.leave_type, 'name', None),
                    'start_date': getattr(r.start_date, 'strftime', lambda *_: str(r.start_date))('%Y-%m-%d') if r.start_date else None,
                    'end_date': getattr(r.end_date, 'strftime', lambda *_: str(r.end_date))('%Y-%m-%d') if r.end_date else None,
                    'reason': r.reason,
                    'status': r.status,
                    'applicant_id': r.applicant_id,
                    'applicant_name': getattr(r.applicant, 'name', None),
                })
                for r in (rows or [])
            ]
            return payload, 200
        except SQLAlchemyError as exc:
            # ORM-level error (likely schema mismatch). Attempt raw SQL fallback selecting existing columns only.
            try:
                insp = inspect(db.engine)
                lr_cols = {c['name'] for c in insp.get_columns('leave_requests')}
                order_col = 'created_at' if 'created_at' in lr_cols else 'id'
                # Build base select with only present columns
                base_cols = ['id','leave_type_id','start_date','end_date','reason','status','current_stage','applicant_id']
                select_cols = [c for c in base_cols if c in lr_cols]
                # Try to join names if related tables and columns exist
                join_user = 'users' in insp.get_table_names() and {'id','name'}.issubset({c['name'] for c in insp.get_columns('users')}) and 'applicant_id' in lr_cols
                join_lt = 'leave_types' in insp.get_table_names() and {'id','name'}.issubset({c['name'] for c in insp.get_columns('leave_types')}) and 'leave_type_id' in lr_cols
                sql = ["SELECT"]
                aliases = {'lr':'leave_requests'}
                sql_cols = [f"lr.{c}" for c in select_cols]
                if join_user:
                    sql_cols.append("u.name AS applicant_name")
                if join_lt:
                    sql_cols.append("lt.name AS leave_type")
                if not sql_cols:
                    return [], 200
                sql.append(", ".join(sql_cols))
                sql.append("FROM leave_requests lr")
                if join_user:
                    sql.append("LEFT JOIN users u ON u.id = lr.applicant_id")
                if join_lt:
                    sql.append("LEFT JOIN leave_types lt ON lt.id = lr.leave_type_id")
                if order_col in lr_cols:
                    sql.append(f"ORDER BY lr.{order_col} DESC")
                raw = " ".join(sql)
                from sqlalchemy import text
                res = db.session.execute(text(raw)).mappings().all()
                # Normalize rows to list of dicts
                payload = []
                for m in res:
                    d = dict(m)
                    # Normalize date formats if present
                    for k in ('start_date','end_date'):
                        v = d.get(k)
                        if hasattr(v, 'strftime'):
                            try: d[k] = v.strftime('%Y-%m-%d')
                            except Exception: d[k] = str(v)
                    payload.append(d)
                return payload, 200
            except Exception as inner_exc:
                logger.exception('Fallback SQL failed fetching leave requests')
                return {'error': 'Database error fetching leave requests', 'detail': str(inner_exc)}, 500
        except Exception as exc:
            logger.exception('Unexpected error fetching leave requests')
            return {'error': 'Unexpected error fetching leave requests', 'detail': str(exc)}, 500


@leave_ns.route('/<int:leave_id>')
class OneLeave(Resource):
    @jwt_required()
    def get(self, leave_id: int):
        user_id, role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        try:
            from app.models.leave import LeaveRequest
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        if row.applicant_id != user_id and not _is_admin_role(role):
            return {'error': 'Forbidden'}, 403
        return {
            'id': row.id,
            'leave_type_id': row.leave_type_id,
            'leave_type': getattr(row.leave_type, 'name', None),
            'start_date': row.start_date.strftime('%Y-%m-%d'),
            'end_date': row.end_date.strftime('%Y-%m-%d'),
            'reason': row.reason,
            'status': row.status,
        }, 200


@leave_ns.route('/cancel/<int:leave_id>')
class CancelLeave(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        user_id, _role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        try:
            from app.models.leave import LeaveRequest
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.filter_by(id=leave_id, applicant_id=user_id).first()
        if not row:
            return {'error': 'Leave request not found'}, 404
        if row.status != 'Pending':
            return {'error': 'Only Pending requests can be cancelled'}, 400
        row.status = 'Cancelled'
        db.session.commit()
        return {'msg': 'Leave request cancelled'}, 200

    @jwt_required()
    def delete(self, leave_id: int):
        user_id, _role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        try:
            from app.models.leave import LeaveRequest
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.filter_by(id=leave_id, applicant_id=user_id).first()
        if not row:
            return {'error': 'Leave request not found'}, 404
        if row.status != 'Pending':
            return {'error': 'Only Pending requests can be cancelled'}, 400
        row.status = 'Cancelled'
        db.session.commit()
        return {'msg': 'Leave request cancelled'}, 200


@leave_ns.route('/recommend/<int:leave_id>')
class Recommend(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        user_id, role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not _is_supervisor_role(role):
            return {'error': 'Forbidden'}, 403
        payload = request.get_json() or {}
        comments = (payload.get('comments') or '').strip()
        try:
            from app.models.leave import LeaveRequest
            from app.models.approval_history import ApprovalHistory
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        stage = (getattr(row, 'current_stage', '') or '').strip().lower()
        if stage and stage != 'department_head':
            return {'error': 'Request is not at Department Head stage'}, 400
        try:
            cols = {c['name'] for c in inspect(db.engine).get_columns('leave_requests')}
        except Exception:
            cols = set()
        if 'supervisor_status' in cols:
            try:
                setattr(row, 'supervisor_status', 'recommended')
            except Exception:
                pass
        try:
            row.current_stage = 'hr_admin'
        except Exception:
            pass
        db.session.add(ApprovalHistory(
            leave_request_id=leave_id,
            approver_id=user_id,
            decision='HOD Recommend Approve',
            comments=comments or None,
        ))
        db.session.commit()
        return {'message': 'Leave recommended by supervisor.'}, 200


@leave_ns.route('/hod_reject/<int:leave_id>')
class HODReject(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        approver_id, role = _current_user_id_and_role()
        if not approver_id:
            return {'error': 'Unauthorized'}, 401
        if not _is_supervisor_role(role):
            return {'error': 'Forbidden: only Department Head can reject at this stage'}, 403
        payload = request.get_json() or {}
        comments = (payload.get('comments') or '').strip()
        try:
            from app.models.leave import LeaveRequest
            from app.models.approval_history import ApprovalHistory
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        status = (row.status or '').strip().lower()
        stage = (row.current_stage or '').strip().lower()
        if status != 'pending' or stage != 'department_head':
            return {'error': 'Only Pending requests at Department Head stage can be rejected'}, 400
        row.status = 'Rejected'
        db.session.add(ApprovalHistory(
            leave_request_id=leave_id,
            approver_id=approver_id,
            decision='Rejected',
            comments=comments
        ))
        db.session.commit()
        return {'message': 'Leave rejected successfully'}, 200

    # Also allow POST for clients sending POST instead of PUT
    @jwt_required()
    def post(self, leave_id: int):
        return self.put(leave_id)


@leave_ns.route('/hr_approve/<int:leave_id>')
class HRApprove(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        # Deprecated: final approval is now done by Clerk.
        return {'error': 'Deprecated endpoint. Use /leave/hr_recommend and /leave/clerk_approve.'}, 410


@leave_ns.route('/hr_recommend/<int:leave_id>')
class HRRecommend(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        user_id, role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not _is_hr_or_admin_role(role):
            return {'error': 'Forbidden'}, 403
        payload = request.get_json() or {}
        decision_raw = (payload.get('decision') or 'approve').strip().lower()
        decision = 'Reject' if decision_raw == 'reject' else 'Approve'
        comments = (payload.get('comments') or '').strip()
        try:
            from app.models.leave import LeaveRequest
            from app.models.approval_history import ApprovalHistory
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        stage = (getattr(row, 'current_stage', '') or '').strip().lower()
        if stage and stage != 'hr_admin':
            return {'error': 'Request is not at HR Admin stage'}, 400
        try:
            cols = {c['name'] for c in inspect(db.engine).get_columns('leave_requests')}
        except Exception:
            cols = set()
        if 'supervisor_status' in cols:
            try:
                if (getattr(row, 'supervisor_status', '') or '').strip().lower() != 'recommended':
                    return {'error': 'Department Head recommendation required before HR recommendation'}, 400
            except Exception:
                pass
        if decision == 'Approve':
            row.status = 'Recommended'
            try:
                row.current_stage = 'clerk'
            except Exception:
                pass
        else:
            row.status = 'Rejected'
            try:
                row.current_stage = 'done'
            except Exception:
                pass
        db.session.add(ApprovalHistory(
            leave_request_id=leave_id,
            approver_id=user_id,
            decision=f'HR Recommend {decision}',
            comments=comments
        ))
        db.session.commit()
        return {'message': ('Leave recommended to Clerk' if decision=='Approve' else 'Leave rejected by HR'), 'recommendation': decision.lower()}, 200


@leave_ns.route('/details/<int:leave_id>')
class LeaveDetails(Resource):
    @jwt_required()
    def get(self, leave_id: int):
        user_id, role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not (_is_clerk_role(role) or _is_hr_or_admin_role(role)):
            return {'error': 'Forbidden'}, 403
        try:
            from app.models.leave import LeaveRequest
            from app.models.approval_history import ApprovalHistory
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        req = (row.to_dict(include_names=True) if hasattr(row, 'to_dict') else {
            'id': row.id,
            'leave_type_id': row.leave_type_id,
            'leave_type': getattr(row.leave_type, 'name', None),
            'start_date': getattr(row.start_date, 'strftime', lambda *_: str(row.start_date))('%Y-%m-%d') if row.start_date else None,
            'end_date': getattr(row.end_date, 'strftime', lambda *_: str(row.end_date))('%Y-%m-%d') if row.end_date else None,
            'reason': row.reason,
            'status': row.status,
            'current_stage': getattr(row, 'current_stage', None),
            'applicant_id': row.applicant_id,
            'applicant_name': getattr(row.applicant, 'name', None),
        })
        history_rows = (
            ApprovalHistory.query
            .filter_by(leave_request_id=leave_id)
            .order_by(ApprovalHistory.decided_at.asc())
            .all()
        )
        history = [
            {
                'id': h.id,
                'decision': h.decision,
                'comments': h.comments,
                'decided_at': h.decided_at.isoformat() if h.decided_at else None,
                'approver_id': h.approver_id,
                'approver_name': getattr(getattr(h, 'approver', None), 'name', None),
            }
            for h in (history_rows or [])
        ]
        return {'request': req, 'history': history}, 200


@leave_ns.route('/reject/<int:leave_id>')
class Reject(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        approver_id, role = _current_user_id_and_role()
        if not approver_id:
            return {'error': 'Unauthorized'}, 401
        if not _is_clerk_role(role):
            return {'error': 'Forbidden: only Clerk can reject leave requests'}, 403
        payload = request.get_json() or {}
        comments = (payload.get('comments') or '').strip()
        if not comments:
            return {'error': 'comments are required to reject a request'}, 400
        try:
            from app.models.leave import LeaveRequest
            from app.models.approval_history import ApprovalHistory
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        status_lower = (row.status or '').strip().lower()
        stage_lower = (getattr(row, 'current_stage', '') or '').strip().lower()
        if status_lower not in {'pending', 'recommended'}:
            return {'error': 'Only Pending/Recommended requests can be rejected'}, 400
        if stage_lower and stage_lower != 'clerk':
            return {'error': 'Request is not at Clerk stage'}, 400
        row.status = 'Rejected'
        try:
            row.current_stage = 'done'
        except Exception:
            pass
        try:
            cols = {c['name'] for c in inspect(db.engine).get_columns('leave_requests')}
        except Exception:
            cols = set()
        if 'approved_by_clerk' in cols:
            try:
                setattr(row, 'approved_by_clerk', approver_id)
            except Exception:
                pass
        if 'approved_at' in cols:
            try:
                setattr(row, 'approved_at', datetime.utcnow())
            except Exception:
                pass
        if 'decision_note' in cols:
            try:
                setattr(row, 'decision_note', comments)
            except Exception:
                pass
        db.session.add(ApprovalHistory(
            leave_request_id=leave_id,
            approver_id=approver_id,
            decision='Rejected',
            comments=comments
        ))
        db.session.commit()
        return {'message': 'Leave request rejected'}, 200

    # Allow POST as well to prevent 405 if client sends POST
    @jwt_required()
    def post(self, leave_id: int):
        return self.put(leave_id)


@leave_ns.route('/clerk_approve/<int:leave_id>')
class ClerkApprove(Resource):
    @jwt_required()
    def put(self, leave_id: int):
        approver_id, role = _current_user_id_and_role()
        if not approver_id:
            return {'error': 'Unauthorized'}, 401
        if not _is_clerk_role(role):
            return {'error': 'Forbidden: only Clerk can approve leave requests'}, 403
        payload = request.get_json() or {}
        comments = (payload.get('comments') or '').strip()
        if not comments:
            return {'error': 'comments are required to approve a request'}, 400
        try:
            from app.models.leave import LeaveRequest
            from app.models.approval_history import ApprovalHistory
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        row = LeaveRequest.query.get(leave_id)
        if not row:
            return {'error': 'Leave request not found'}, 404
        status_lower = (row.status or '').strip().lower()
        stage_lower = (getattr(row, 'current_stage', '') or '').strip().lower()
        if status_lower not in {'pending', 'recommended'}:
            return {'error': 'Only Pending/Recommended requests can be approved'}, 400
        if stage_lower and stage_lower != 'clerk':
            return {'error': 'Request is not at Clerk stage'}, 400
        row.status = 'Approved'
        try:
            row.current_stage = 'done'
        except Exception:
            pass
        try:
            cols = {c['name'] for c in inspect(db.engine).get_columns('leave_requests')}
        except Exception:
            cols = set()
        if 'approved_by_clerk' in cols:
            try:
                setattr(row, 'approved_by_clerk', approver_id)
            except Exception:
                pass
        if 'approved_at' in cols:
            try:
                setattr(row, 'approved_at', datetime.utcnow())
            except Exception:
                pass
        if 'decision_note' in cols:
            try:
                setattr(row, 'decision_note', comments)
            except Exception:
                pass
        db.session.add(ApprovalHistory(
            leave_request_id=leave_id,
            approver_id=approver_id,
            decision='Approved',
            comments=comments or 'Approved by Clerk'
        ))
        db.session.commit()
        return {'message': 'Leave approved by Clerk.'}, 200

    # Allow POST as well to prevent 405 if client sends POST
    @jwt_required()
    def post(self, leave_id: int):
        return self.put(leave_id)


@leave_ns.route('/types')
class LeaveTypes(Resource):
    @jwt_required()
    def get(self):
        from app.models.leavetype import LeaveType
        leave_types = LeaveType.query.all()
        return [
            {
                'id': lt.id,
                'name': lt.name,
                'description': lt.description,
                'max_days_allowed': lt.max_days_allowed,
            }
            for lt in leave_types
        ], 200


@leave_ns.route('/pending')
class PendingForHOD(Resource):
    @jwt_required()
    def get(self):
        user_id, role = _current_user_id_and_role()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not _is_supervisor_role(role):
            return {'error': 'Forbidden'}, 403
        try:
            from app.models.user import User
            from app.models.leave import LeaveRequest
            from app.models.department import Department
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        try:
            logger.info(f"leave.pending request by user_id=%s role=%s", user_id, role)
        except Exception:
            pass
        try:
            insp = inspect(db.engine)
            tables = set(insp.get_table_names())
            if 'leave_requests' not in tables or 'users' not in tables:
                return [], 200
            lr_cols = {c['name'] for c in insp.get_columns('leave_requests')}
        except Exception:
            lr_cols = set()
        head_user = User.query.get(user_id)
        dept_id = None
        if head_user:
            dept_id = getattr(head_user, 'department_id', None)
        if not dept_id:
            dept = Department.query.filter_by(head_id=user_id).first()
            if dept:
                dept_id = dept.id
        if not dept_id:
            return {'error': 'Department not assigned'}, 400
        # Ensure we can join unambiguously via applicant_id
        if 'applicant_id' not in lr_cols:
            return [], 200
        q = LeaveRequest.query.join(User, LeaveRequest.applicant_id == User.id).filter(User.department_id == dept_id)
        if 'status' in lr_cols:
            q = q.filter(LeaveRequest.status == 'Pending')
        if 'current_stage' in lr_cols:
            q = q.filter(LeaveRequest.current_stage == 'department_head')
        try:
            order_attr = LeaveRequest.created_at if 'created_at' in lr_cols else LeaveRequest.id
            pending_leaves = q.order_by(order_attr.desc()).all()
        except Exception:
            pending_leaves = q.all()
        try:
            logger.info(f"leave.pending dept_id=%s count=%s", dept_id, len(pending_leaves))
        except Exception:
            pass
        return [
            {
                'id': lr.id,
                'applicant_name': getattr(lr.applicant, 'name', None),
                'leave_type': getattr(lr.leave_type, 'name', None),
                'start_date': lr.start_date.strftime('%Y-%m-%d'),
                'end_date': lr.end_date.strftime('%Y-%m-%d'),
                'reason': lr.reason,
                'status': lr.status,
                'created_at': lr.created_at.isoformat(),
            }
            for lr in pending_leaves
        ], 200
