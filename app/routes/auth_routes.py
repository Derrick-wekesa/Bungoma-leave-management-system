# Imported necessary modules
from datetime import timedelta
from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)           

from ..extensions import db
from ..models import User

auth_bp = Blueprint("auth", __name__)

# In-memory blacklist (use Redis/DB in production)
jwt_blacklist = set()


# ------------------------
# REGISTER
# ------------------------
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json()

    if not data or not data.get("email") or not data.get("password"):
        return jsonify({"error": "Missing required fields"}), 400

    if User.query.filter_by(email=data["email"]).first():
        return jsonify({"error": "Email already exists"}), 400

    user = User(
        name=data.get("name"),
        email=data["email"],
        role=data.get("role", "employee")
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.commit()

    return jsonify({"msg": "User registered successfully"}), 201


# ------------------------
# LOGIN
# ------------------------
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json()

    if not data or not data.get("email") or not data.get("password"):
        return jsonify({"error": "Missing credentials"}), 400

    user = User.query.filter_by(email=data["email"]).first()

    if not user or not user.check_password(data["password"]):
        return jsonify({"error": "Invalid credentials"}), 401

    # Create tokens
    access_token = create_access_token(
        identity={"id": user.id, "role": user.role},
        expires_delta=timedelta(hours=1)
    )
    refresh_token = create_refresh_token(
        identity={"id": user.id, "role": user.role}
    )

    return jsonify({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role
        }
    }), 200


# ------------------------
# LOGOUT
# ------------------------
@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]  # unique token ID
    jwt_blacklist.add(jti)
    return jsonify({"msg": "User logged out successfully"}), 200


# ------------------------
# TOKEN REFRESH
# ------------------------
@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    identity = get_jwt_identity()
    new_access_token = create_access_token(identity=identity, expires_delta=timedelta(hours=1))
    return jsonify({"access_token": new_access_token}), 200


# ------------------------
# BLACKLIST CHECK CALLBACK
# ------------------------
from flask_jwt_extended import JWTManager
from ..extensions import jwt  # assuming jwt = JWTManager(app) is initialized in extensions.py

@jwt.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload: dict):
    return jwt_payload["jti"] in jwt_blacklist
