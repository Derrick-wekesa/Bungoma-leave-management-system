from datetime import datetime
from app.extensions import db
from .approval_history import ApprovalHistory

class LeaveRequest(db.Model):
    __tablename__ = 'leave_requests'

    id = db.Column(db.Integer, primary_key=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.String(255), nullable=False)

    

    # Two-step approval statuses
    status = db.Column(db.String(20), default="pending")  # values: pending, recommended, rejected
    current_stage = db.Column(db.String(20), default="department_head")     # values: department_head, hr_admin
    # Clerk finalization fields
    decision_note = db.Column(db.Text, nullable=True)
    approved_by_clerk = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    applicant_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    leave_type_id = db.Column(db.Integer, db.ForeignKey('leave_types.id'), nullable=False)

    # ORM relationships
    applicant = db.relationship(
        "User",
        foreign_keys=[applicant_id],
        back_populates="leave_requests"
    )
    leave_type = db.relationship("LeaveType", back_populates="leave_requests")

    approvals = db.relationship("ApprovalHistory", back_populates="leave_request", cascade="all, delete-orphan")

    def to_dict(self, include_names: bool = False):
        try:
            start = self.start_date.strftime('%Y-%m-%d') if self.start_date else None
        except Exception:
            start = str(self.start_date) if self.start_date is not None else None
        try:
            end = self.end_date.strftime('%Y-%m-%d') if self.end_date else None
        except Exception:
            end = str(self.end_date) if self.end_date is not None else None
        d = {
            'id': self.id,
            'leave_type_id': self.leave_type_id,
            'start_date': start,
            'end_date': end,
            'reason': self.reason,
            'status': self.status,
            'current_stage': self.current_stage,
            'decision_note': getattr(self, 'decision_note', None),
            'approved_by_clerk': getattr(self, 'approved_by_clerk', None),
            'approved_at': self.approved_at.isoformat() if getattr(self, 'approved_at', None) else None,
            'applicant_id': self.applicant_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_names:
            try:
                d['leave_type'] = getattr(self.leave_type, 'name', None)
            except Exception:
                d['leave_type'] = None
            try:
                d['applicant_name'] = getattr(self.applicant, 'name', None)
            except Exception:
                d['applicant_name'] = None
        return d

    def __repr__(self):
        return f"<LeaveRequest {self.id} - {self.status}>"
