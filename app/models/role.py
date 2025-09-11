from sqlalchemy import Column, Integer, String
from app.extensions import db

from app import db

class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)  # e.g. Employee, Manager, HR/Admin
    description = db.Column(db.String(200), nullable=True)

    # Relationships
    users = db.relationship("User", back_populates="role", lazy=True)

    def __repr__(self):
        return f"<Role {self.name}>"

