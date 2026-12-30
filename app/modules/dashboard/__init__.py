"""Module 3: Frontend and Live Dashboard (Bootstrap 5 + JS + Socket.IO)."""

from flask import Blueprint

dashboard_bp = Blueprint(
    "dashboard",
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/dashboard-static",
)

from app.modules.dashboard import routes  # noqa: E402, F401
