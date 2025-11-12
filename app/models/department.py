from datetime import datetime
from app.extensions import db

from datetime import datetime
from app.extensions import db


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Foreign key for department head
    head_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    #  Relationships
    users = db.relationship(
        "User",
        back_populates="department",
        foreign_keys="User.department_id",  # tell SQLAlchemy to use this FK
        lazy=True
    )

    head = db.relationship(
        "User",
        foreign_keys=[head_id],
        back_populates="headed_department",
        lazy=True
    )

    def __repr__(self):
        return f"<Department {self.name}>"
