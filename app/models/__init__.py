# app/__init__.py
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_mail import Mail
from flask_cors import CORS
from .routes.auth_routes import auth_bp
from .routes.leave_routes import leave_bp

from config import config_by_name

# app/__init__.py
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from flask_mail import Mail
from flask_cors import CORS
from flask_migrate import Migrate   

# Import blueprints
from .routes.auth_routes import auth_bp
from .routes.leave_routes import leave_bp   

from config import config_by_name

# Initialize extensions
db = SQLAlchemy()
jwt = JWTManager()
mail = Mail()
migrate = Migrate()

def create_app(config_name="development"):
    """
    Application factory function
    :param config_name: one of 'development', 'testing', 'production'
    """
    app = Flask(__name__)

    # Load config from config.py
    app.config.from_object(config_by_name[config_name])

    # Initialize extensions with app
    db.init_app(app)
    jwt.init_app(app)
    mail.init_app(app)
    migrate.init_app(app, db)
    CORS(app)  # allow cross-origin requests for all domains on all routes

    # Register blueprints (routes)
    app.register_blueprint(auth_bp, url_prefix="api/auth")
    app.register_blueprint(leave_bp, url_prefix="/leave")

    return app
    












































































































                                                                                                                                                1                                                                                                                                                                                                                                                                                         