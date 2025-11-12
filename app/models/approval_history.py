from datetime import datetime
from app.extensions import db


class ApprovalHistory(db.Model):
    __tablename__ = 'approval_history'

    id = db.Column(db.Integer, primary_key=True)
    leave_request_id = db.Column(
        db.Integer,
        db.ForeignKey("leave_requests.id", ondelete="CASCADE"),
        nullable=False
    )
    approver_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Used a string column to avoid cross-db enum migration pain
    decision = db.Column(
        db.String(20),
        nullable=False,
        default="Pending"
    )  # values: "Pending", "Approved", "Rejected"

    comments = db.Column(db.Text, nullable=True)
    decided_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # relationships (LeaveRequest model defines back_populates="approvals")
    leave_request = db.relationship("LeaveRequest", back_populates="approvals", lazy="joined")
    approver = db.relationship("User", backref=db.backref("approvals_given", lazy="dynamic"))

    def to_dict(self):
        return {
            "id": self.id,
            "leave_request_id": self.leave_request_id,
            "approver_id": self.approver_id,
            "decision": self.decision,
            "comments": self.comments,
            "decided_at": self.decided_at.isoformat() if self.decided_at else None,
        }

    def __repr__(self):
        return f"<ApprovalHistory id={self.id} leave_request={self.leave_request_id} approver={self.approver_id} decision={self.decision}>"
