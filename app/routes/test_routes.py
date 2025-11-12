from flask import Blueprint, jsonify


test_bp = Blueprint("test", __name__)


@test_bp.get("/")
def test_index():
    return jsonify({"status": "Backend is running"}), 200


@test_bp.get("/ping")
def test_ping():
    return jsonify({"pong": True}), 200


