from app.extensions import db


class LeaveType(db.Model):
    __tablename__ = 'leave_types'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    max_days_allowed = db.Column(db.Integer, nullable=False, default=90)
    



    # workflow fields
    clerk_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    clerk_status = db.Column(db.String(20), nullable=False, default='pending')  # pending, recommended, rejected
    hr_admin_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    hr_admin_status = db.Column(db.String(20), nullable=False, default='pending')    # pending, approved, rejected

    # Relationship with leave requests
    leave_requests = db.relationship("LeaveRequest", back_populates="leave_type", lazy=True)

    def __repr__(self):
        return f"<LeaveType {self.name}>"
    


    # seeder utility function
def seed_leave_type(name, description, max_days_allowed):
    leave_type = LeaveType.query.filter_by(name=name).first()
    if not leave_type:
        leave_type = LeaveType(
            name=name,
            description=description,
            max_days_allowed=max_days_allowed
        )
        db.session.add(leave_type)
        db.session.commit()



# defining all leave types
def seed_all_leave_types():
        """Seeds all Bungoma County Assembly leave types into the database."""
        seed_leave_type("Annual Leave", "Standard annual leave for employees.", 90)
        seed_leave_type("Maternity Leave", "Leave for childbirth and recovery (female officers).", 90)
        seed_leave_type("Paternity Leave", "Leave for male officers upon childbirth.", 10)
        seed_leave_type("Child Adoption Leave", "Leave for female officers adopting a child.")
        seed_leave_type("Unpaid Leave", "Leave without pay.", 60)
        seed_leave_type("Compassionate Leave", "Leave granted due to death/serious illness of close relative.", 10)  
        seed_leave_type("Special Leave for Sportsmen", "Leave granted to sportsmen representing the county/state.")
        seed_leave_type("Sick Leave", "Leave for illness or medical treatment.", 90)
        seed_leave_type("Terminal Leave", "Leave taken at the end of service.", 30)
        seed_leave_type("Examination Leave", "Leave for sitting official examinations.", 10)
        seed_leave_type("Festive Leave", "Leave for festive periods (not more than 2 days).", 2)

    