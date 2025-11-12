from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db
from ..models import Department
from ..utils import role_required
import logging

department_bp = Blueprint("department", __name__, url_prefix="/departments")
logger = logging.getLogger(__name__)

# ------------------------
# CREATE DEPARTMENT
# ------------------------
@department_bp.route("/", methods=["POST"])
@jwt_required()
@role_required("admin")
def create_department():
    data = request.get_json()

    if not data or not data.get("name"):
        return jsonify({"error": "Department name is required"}), 400

    if Department.query.filter_by(name=data["name"]).first():
        return jsonify({"error": "Department already exists"}), 409

    try:
        dept = Department(name=data["name"])
        db.session.add(dept)
        db.session.commit()
        logger.info(f"Department created: {dept.name} by user {get_jwt_identity()}")
        return jsonify({"msg": "Department created", "id": dept.id}), 201
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating department: {str(e)}")
        return jsonify({"error": "Failed to create department"}), 500

# ------------------------
# LIST DEPARTMENTS (Paginated)
# ------------------------
@department_bp.route("/", methods=["GET"])
@jwt_required()
def list_departments():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)

    try:
        pagination = Department.query.paginate(page=page, per_page=per_page, error_out=False)
        departments = [{"id": d.id, "name": d.name} for d in pagination.items]

        return jsonify({
            "departments": departments,
            "total": pagination.total,
            "pages": pagination.pages,
            "current_page": pagination.page
        }), 200
    except Exception as e:
        logger.error(f"Error listing departments: {str(e)}")
        return jsonify({"error": "Failed to retrieve departments"}), 500

from ..models import LeaveRequest, User, LeaveType  




@department_bp.route("/leave-requests", methods=["GET"])
@jwt_required()
def list_department_leave_requests():
    """List all leave requests from employees in the department of the current head."""
    try:
        identity = get_jwt_identity()

        #  Ensure the user is a department head
        if not isinstance(identity, dict) or identity.get("role", "").lower() != "department_head":
            return jsonify({"error": "Access denied. Only department heads can view this."}), 403

        #  Get the department of the head
        head_user = User.query.get(identity.get("id"))
        if not head_user or not head_user.department_id:
            return jsonify({"error": "No department assigned to this head."}), 404

        dept_id = head_user.department_id

        # 3 Get all leave requests for employees in this department
        requests = (
            LeaveRequest.query.join(User)
            .filter(User.department_id == dept_id)
            .order_by(LeaveRequest.created_at.desc())
            .all()
        )

        # 4 Format response
        data = [
            {
                "id": lr.id,
                "employee_name": getattr(lr.applicant, "name", None),
                "leave_type": getattr(lr.leave_type, "name", None),
                "start_date": lr.start_date.strftime("%Y-%m-%d"),
                "end_date": lr.end_date.strftime("%Y-%m-%d"),
                "status": lr.status,
                "created_at": lr.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for lr in requests
        ]

        return jsonify(data), 200

    except Exception as e:
        logger.error(f"Error fetching department leave requests: {str(e)}")
        return jsonify({"error": "Failed to retrieve department leave requests"}), 500
