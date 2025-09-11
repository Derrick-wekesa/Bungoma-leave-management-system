from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.extensions import db

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)  # store hashed passwords
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

   
    # Foreign Keys
    department_id = db.Column(db.Integer, db.ForeignKey("departments.id"), nullable=False)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False)

    # Relationships
    department = db.relationship("Department", back_populates="users")
    role = db.relationship("Role", back_populates="users")
    leaves = db.relationship("Leave", back_populates="user", lazy=True)
    approvals = db.relationship("ApprovalHistory", back_populates="approver", lazy=True)

    def __repr__(self):
        return f"<User {self.name} ({self.email})>