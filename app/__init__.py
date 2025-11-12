# importing necessary libraries
from flask import Flask, jsonify
import os
from flask_cors import CORS
from dotenv import load_dotenv
from flask_restx import Namespace, Resource

from .config import config_by_name
from .extensions import db, migrate, jwt, api
from app.apis.auth_api import auth_ns
from app.apis.leave_api import leave_ns
from app.apis.admin_api import admin_ns
from app.apis.approval_api import approval_ns
from app.apis.public_api import public_ns
from app.apis.test_api import test_ns
from app.apis.employee_api import employees_ns

# Load environment variables from .env file (optional)
load_dotenv()


def create_app(config_name="development"):
    # Resolve absolute paths to the frontend directory
    _here = os.path.dirname(__file__)
    _root = os.path.abspath(os.path.join(_here, "..", ".."))
    _static_folder = os.path.join(_root, "Frontend")
    _template_folder = os.path.join(_root, "Frontend", "pages")

    # Serve static frontend and templates
    app = Flask(
        __name__,
        static_folder=_static_folder,
        template_folder=_template_folder,
        static_url_path=""
    )

    # Load configuration
    app.config.from_object(config_by_name[config_name])

    # Initialize extensions with app
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    api.init_app(app)

    # JWT error handlers: return clean 401 JSON instead of 500 on token issues
    @jwt.expired_token_loader
    def _expired_token_callback(jwt_header, jwt_payload):
        # Token has expired – instruct client to re-authenticate
        return jsonify(success=False, message="Token expired. Please log in again."), 401

    @jwt.invalid_token_loader
    def _invalid_token_callback(error_msg: str):
        # Signature/claims invalid
        return jsonify(success=False, message="Invalid token. Please log in again.", detail=error_msg), 401

    @jwt.unauthorized_loader
    def _missing_token_callback(error_msg: str):
        # Missing Authorization header / wrong type
        return jsonify(success=False, message="Authorization token missing.", detail=error_msg), 401

    @jwt.revoked_token_loader
    def _revoked_token_callback(jwt_header, jwt_payload):
        return jsonify(success=False, message="Token has been revoked. Please log in again."), 401

    @jwt.needs_fresh_token_loader
    def _fresh_token_required(jwt_header, jwt_payload):
        return jsonify(success=False, message="Fresh token required. Please log in again."), 401
    demo_ns = Namespace("demo", description="Demo endpoints")
    @demo_ns.route("/ping")
    class DemoPing(Resource):
        def get(self):
            return {"pong": True}
    api.add_namespace(demo_ns, path="/demo")
    # Register RESTX namespaces
    api.add_namespace(auth_ns, path="/auth")
    api.add_namespace(leave_ns, path="/leave")
    api.add_namespace(admin_ns, path="/admin")
    api.add_namespace(approval_ns, path="/approval")
    api.add_namespace(public_ns, path="/public")
    api.add_namespace(test_ns, path="/test")
    api.add_namespace(employees_ns, path="/employees")
    # Allow frontend dev server origins (include 5500/8080 on localhost and 127.0.0.1)
    CORS(app, resources={
        r"/api/*": {
            "origins": [
                "http://127.0.0.1:8080",
                "http://localhost:8080",
                "http://127.0.0.1:5500",
                "http://localhost:5500"
            ]
        }
    })

    # Import and register remaining blueprints (not yet migrated to RESTX)
    # from app.routes.admin_routes import admin_bp  # migrated to RESTX
    # from app.routes.leave_routes import leave_bp  # migrated to RESTX
    # from app.routes.test_routes import test_bp  # migrated to RESTX
    # from app.routes.approval_routes import approval_bp  # migrated to RESTX
    # from app.routes.public_routes import public_bp  # migrated to RESTX
    from app.utils.errors import register_default_handlers
    # app.register_blueprint(admin_bp, url_prefix="/api/admin")  # now provided by RESTX
    # app.register_blueprint(leave_bp, url_prefix="/api/leave")  # now provided by RESTX
    # app.register_blueprint(test_bp, url_prefix="/api/test")  # now provided by RESTX
    # app.register_blueprint(approval_bp)  # now provided by RESTX
    # app.register_blueprint(public_bp, url_prefix="/api/public")  # now provided by RESTX

    # JSON error responses
    register_default_handlers(app)

    # Register non-RESTX blueprints
    try:
        from app.routes.reports_routes import reports_bp
        app.register_blueprint(reports_bp, url_prefix="/api/reports")
    except Exception:
        # If reports blueprint is missing or fails to import, skip registration
        # (useful for migration phases); errors will surface in logs.
        pass

    # Root page serves static frontend/index.html
    from flask import render_template, send_from_directory, redirect

    @app.get("/")
    def index():
        return app.send_static_file("Index.html")

    # API health route for frontend connectivity checks
    @app.get("/api/health")
    def api_health():
        return {"status": "Backend is running"}

    @app.get("/docs")
    def docs_redirect():
        return redirect("/api/docs")

    # Optional: serve extra frontend subfolders explicitly if needed
    @app.get("/pages/<path:filename>")
    def serve_pages(filename: str):
        return send_from_directory(f"{app.static_folder}/pages", filename)

    # automatic seeding of leave types during app creation (Flask 3 compatible)
    from app.models.leavetype import LeaveType

    def _ensure_leave_requests_columns() -> None:
        try:
            from sqlalchemy import text
            with db.engine.connect() as conn:
                res = conn.execute(text("PRAGMA table_info('leave_requests')"))
                cols = {row[1] for row in res}
                to_add = []
                if 'decision_note' not in cols:
                    to_add.append("ALTER TABLE leave_requests ADD COLUMN decision_note TEXT")
                if 'approved_by_clerk' not in cols:
                    to_add.append("ALTER TABLE leave_requests ADD COLUMN approved_by_clerk INTEGER")
                if 'approved_at' not in cols:
                    to_add.append("ALTER TABLE leave_requests ADD COLUMN approved_at DATETIME")
                if 'current_stage' not in cols:
                    to_add.append("ALTER TABLE leave_requests ADD COLUMN current_stage VARCHAR(20)")
                for stmt in to_add:
                    conn.execute(text(stmt))
        except Exception:
            pass

    def _seed_leave_types() -> None:
        # Skip seeding if schema isn't ready (e.g., before migrations). This avoids
        # ORM queries that would select missing columns like clerk_id on leave_types.
        try:
            from sqlalchemy import text
            with db.engine.connect() as conn:
                res = conn.execute(text("PRAGMA table_info('leave_types')"))
                cols = {row[1] for row in res}  # row[1] is column name
                # Require at least the base columns to proceed. Also ensure newer columns
                # exist to prevent SELECT failures from ORM-mapped attributes.
                required_base = {"id", "name", "description", "max_days_allowed"}
                required_new = {"clerk_id", "clerk_status", "hr_admin_id", "hr_admin_status"}
                if not required_base.issubset(cols) or not required_new.issubset(cols):
                    return
        except Exception:
            # On any introspection error, skip seeding silently
            return
        default_leaves = [
            {"name": "Annual Leave", "max_days_allowed": 90},
            {"name": "Maternity Leave", "max_days_allowed": 90},
            {"name": "Paternity Leave", "max_days_allowed": 10},
            {"name": "Child Adoption Leave", "max_days_allowed": 90},
            {"name": "Unpaid Leave", "max_days_allowed": 60},
            {"name": "Compassionate Leave", "max_days_allowed": 7},
            {"name": "Special Leave (Sportsmen)", "max_days_allowed": 15},
            {"name": "Sick Leave", "max_days_allowed": 90},
            {"name": "Terminal Leave", "max_days_allowed": 30},
            {"name": "Examination Leave", "max_days_allowed": 10},
            {"name": "Festive Leave", "max_days_allowed": 2},
        ]

        for leave in default_leaves:
            existing = LeaveType.query.filter_by(name=leave["name"]).first()
            if not existing:
                db.session.add(LeaveType(
                    name=leave["name"],
                    max_days_allowed=leave["max_days_allowed"],
                ))
        db.session.commit()

    with app.app_context():
        _ensure_leave_requests_columns()
        _seed_leave_types()

    return app
