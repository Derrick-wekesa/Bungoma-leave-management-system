from flask_restx import Namespace, Resource
from app.extensions import db

public_ns = Namespace('public', description='Public information endpoints')

@public_ns.route('/summary')
class Summary(Resource):
    def get(self):
        try:
            from app.models.user import User
            from app.models.leavetype import LeaveType
            from app.models.leave import LeaveRequest
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500
        users = db.session.query(User).count()
        leave_types = db.session.query(LeaveType).count()
        requests_total = db.session.query(LeaveRequest).count()
        pending = db.session.query(LeaveRequest).filter_by(status='Pending').count()
        return {
            'users': users,
            'leave_types': leave_types,
            'leave_requests': requests_total,
            'pending_requests': pending,
        }, 200
