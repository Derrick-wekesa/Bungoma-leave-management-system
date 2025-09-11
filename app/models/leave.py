from sqlalchemy import Column, Integer, String, Date, ForeignKey, DateTime, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
from app.extensions import db

class LeaveStatusEnum(Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"

class LeaveRequest(db.Model):
    __tablename__ = 'leave_requests'
    id = Column(Integer, primary_key=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    reason = Column(String(255), nullable=False)
    
    status = Column(String(20), default="Pending")  # overall status
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    applicant_id = Column(Integer, ForeignKey('users.id'))
    leave_type_id = Column(Integer, ForeignKey('leave_types.id'))

    applicant = relationship("User", back_populates="leave_requests")
    leave_type = relationship("LeaveType")

    approvals = relationship("ApprovalHistory", back_populates="leave_request", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<LeaveRequest {self.id} - {self.status}>"
