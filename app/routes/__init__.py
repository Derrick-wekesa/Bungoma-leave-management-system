#routes /__init__.py
from flask import Blueprint
from .routes.auth_routes import auth_bp
from .routes.employee_routes import employee_bp
from .routes.department_routes import department_bp
from .routes.admin_routes import admin_bp
from .routes.leave_routes import leave_bp   

auth_bp = Blueprint("auth", __name__)
employee_bp = Blueprint("employee", __name__)
department_bp = Blueprint("department", __name__)
admin_bp = Blueprint("admin", __name__)
leave_bp = Blueprint("leave", __name__)
