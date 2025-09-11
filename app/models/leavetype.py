from sqlalchemy import Column, Integer, String
from app.extensions import db

class LeaveType(db.Model):
    __tablename__ = 'leave_types'
    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)  # e.g. Annual, Sick, Maternity, etc.
    description = db.colummn(db.Text, nullable=True)
    max_days_allowed = Column(Integer, nullable=False, default=90)  # e.g. 20 days for annual leave


    #Relationship with leaves
    leaves = db.relationship("Leave", back_populates="leave_type", lazy=True)

    
    def __repr__(self):
        return f"<LeaveType {self.name}>"
    