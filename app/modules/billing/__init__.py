"""Module 4: Billing, Payments, and Multi-Branch Analytics."""

from flask import Blueprint

billing_bp = Blueprint("billing", __name__)

from app.modules.billing import routes  # noqa: E402, F401
