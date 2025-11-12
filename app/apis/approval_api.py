from flask import request
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.services.leave_workflow_service import (
    hod_decision,
    clerk_recommendation,
    hr_final_decision,
)

approval_ns = Namespace('approval', description='Approval workflow endpoints')

hod_model = approval_ns.model('HODDecision', {
    'approve': fields.Boolean(required=True),
    'comments': fields.String,
})

clerk_model = approval_ns.model('ClerkRecommendation', {
    'recommended': fields.Boolean(required=True),
    'comments': fields.String,
})

hr_model = approval_ns.model('HRDecision', {
    'approve': fields.Boolean(required=True),
    'comments': fields.String,
})


def _current_user():
    ident = get_jwt_identity()
    if isinstance(ident, dict):
        return ident.get('id'), (ident.get('role') or '').lower()
    return None, ''


def _require_role(role: str, actual_role: str) -> bool:
    return actual_role == role.lower()


@approval_ns.route('/hod/<int:leave_id>')
class HODReview(Resource):
    @jwt_required()
    @approval_ns.expect(hod_model, validate=True)
    def post(self, leave_id: int):
        user_id, role = _current_user()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not _require_role('hod', role):
            return {'error': 'Forbidden'}, 403
        payload = request.get_json() or {}
        approve = bool(payload.get('approve', False))
        comments = (payload.get('comments') or '').strip() or None
        try:
            status, action = hod_decision(leave_id, user_id, approve, comments)
            return {'msg': 'HOD decision recorded', 'status': status, 'action': action}, 200
        except ValueError as e:
            return {'error': str(e)}, 404


@approval_ns.route('/clerk/<int:leave_id>')
class ClerkReview(Resource):
    @jwt_required()
    @approval_ns.expect(clerk_model, validate=True)
    def post(self, leave_id: int):
        user_id, role = _current_user()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if not _require_role('clerk', role):
            return {'error': 'Forbidden'}, 403
        payload = request.get_json() or {}
        recommended = bool(payload.get('recommended', False))
        comments = (payload.get('comments') or '').strip() or None
        try:
            status, action = clerk_recommendation(leave_id, user_id, recommended, comments)
            return {'msg': 'Clerk recommendation recorded', 'status': status, 'action': action}, 200
        except ValueError as e:
            return {'error': str(e)}, 404


@approval_ns.route('/hr/<int:leave_id>')
class HRReview(Resource):
    @jwt_required()
    @approval_ns.expect(hr_model, validate=True)
    def post(self, leave_id: int):
        user_id, role = _current_user()
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        if role not in {'hr', 'hr admin', 'hr_admin', 'admin'}:
            return {'error': 'Forbidden'}, 403
        payload = request.get_json() or {}
        approve = bool(payload.get('approve', False))
        comments = (payload.get('comments') or '').strip() or None
        try:
            status, action = hr_final_decision(leave_id, user_id, approve, comments)
            return {'msg': 'HR decision recorded', 'status': status, 'action': action}, 200
        except ValueError as e:
            return {'error': str(e)}, 404
