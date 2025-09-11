pipfrom sqlalchemy import Column, Integer, String
from app.extensions import db
from datetime import datetime

class Department(db.Model):
    __tablename__ = 'departments'


    id = Column(Integer, primary_key=True)
    name = db.columns.String(100), unique=True, nullable=False)
    description = db.Column(db.Text(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    def __repr__(self):
        return f"<Department {self.name}>"
