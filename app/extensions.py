from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_restx import Api

# Centralized extension instances
db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
api = Api(title="Leave Management API", version="1.0", prefix="/api", doc="/docs")


