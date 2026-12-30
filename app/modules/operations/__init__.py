"""Module 1: Customer, Vehicle, and Job Card Management."""

from flask import Blueprint

operations_bp = Blueprint("operations", __name__)

from app.modules.operations import routes  # noqa: E402, F401
