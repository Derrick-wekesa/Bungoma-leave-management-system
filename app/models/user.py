from datetime import datetime
from app.extensions import db
from app.services.auth_service import (
    get_password_hash,
    verify_password,
)



class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(50), nullable=False, default="employee")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=True)

    # Relationships
    department = db.relationship(
        "Department",
        back_populates="users",
        lazy=True,
        foreign_keys=[department_id]
    )

    headed_department = db.relationship(
        "Department",
        back_populates="head",
        uselist=False,
        foreign_keys="Department.head_id",
        lazy=True
    )

    leave_requests = db.relationship(
        "LeaveRequest",
        back_populates="applicant",
        lazy=True,
        cascade="all, delete-orphan",
        foreign_keys="LeaveRequest.applicant_id"
    )

    def __repr__(self):
        return f"<User {self.id} {self.email}>"

 # Password utilities
    def set_password(self, raw_password: str) -> None:
        """Hashes and stores the password."""
        self.password = get_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verifies a raw password against the stored hash."""
        return verify_password(raw_password, self.password)        
