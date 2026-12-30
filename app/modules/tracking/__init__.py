"""Module 2: Authentication, Role Management, and Real-Time Service Tracking."""

from flask import Blueprint

auth_bp = Blueprint("auth", __name__)
tracking_bp = Blueprint("tracking", __name__)

from app.modules.tracking import auth_routes, routes  # noqa: E402, F401
