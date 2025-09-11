# importing necessary libraries
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from dotenv import load_dotenv
import os

from .config import DevelopmentConfig, ProductionConfig

# Load environment variables from .env file
load_dotenv()

# initializing extensions globally
db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    
    # Load configuration (use Development for now)
    app.config.from_object(DevelopmentConfig)

    # Initialize extensions with app
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    CORS(app)

    # Import and register blueprints
    #from app.routes.auth_routes import auth_bp
    #from app.routes.employee_routes import employee_bp
    #from app.routes.departments_routes import department_bp
    #from app.routes.admin_routes import admin_bp
    #from app.routes.leave_routes import leave_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(employee_bp, url_prefix="/api/employee")
    app.register_blueprint(department_bp, url_prefix="/api/department")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(leave_bp, url_prefix="/api/leave")

    return app
