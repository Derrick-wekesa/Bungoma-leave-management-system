from __future__ import annotations

import logging
from typing import Any, Tuple

from flask import jsonify


logger = logging.getLogger("leave_app")


def json_error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def log_exception(exc: Exception, message: str = "Unhandled error") -> None:
    logger.exception("%s: %s", message, exc)


def register_default_handlers(app) -> None:
    @app.errorhandler(400)
    def handle_400(err: Any):
        return json_error(getattr(err, "description", "Bad request"), 400)

    @app.errorhandler(401)
    def handle_401(err: Any):
        return json_error("Unauthorized", 401)

    @app.errorhandler(403)
    def handle_403(err: Any):
        return json_error("Forbidden", 403)

    @app.errorhandler(404)
    def handle_404(err: Any):
        return json_error("Not Found", 404)

    @app.errorhandler(500)
    def handle_500(err: Any):
        log_exception(err, "Internal server error")
        return json_error("Internal server error", 500)


