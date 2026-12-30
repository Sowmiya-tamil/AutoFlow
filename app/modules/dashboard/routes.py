"""Server-rendered HTML page routes for Module 3 (Dashboard).

All data loading, authentication checks, role-based UI visibility, and
real-time updates are handled cleanly via the existing /api/v1 REST endpoints
and Socket.IO client (no direct SQLAlchemy queries in views).
"""

from flask import redirect, render_template, url_for
from flask_login import current_user

from app.modules.dashboard import dashboard_bp


@dashboard_bp.get("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))
    return redirect(url_for("dashboard.login"))


@dashboard_bp.get("/login")
def login():
    return render_template("dashboard/login.html")


@dashboard_bp.get("/dashboard")
def overview():
    return render_template("dashboard/overview.html", active_page="overview")


@dashboard_bp.get("/board")
def board():
    return render_template("dashboard/live_board.html", active_page="board")


@dashboard_bp.get("/job-cards")
def job_cards():
    return render_template("dashboard/job_cards.html", active_page="job_cards")


@dashboard_bp.get("/job-cards/<int:job_card_id>")
def job_card_detail(job_card_id: int):
    return render_template(
        "dashboard/job_card_detail.html",
        active_page="job_cards",
        job_card_id=job_card_id,
    )


@dashboard_bp.get("/customers")
def customers():
    return render_template("dashboard/customers.html", active_page="customers")


@dashboard_bp.get("/vehicles")
def vehicles():
    return render_template("dashboard/vehicles.html", active_page="vehicles")


@dashboard_bp.get("/billing")
def billing():
    return render_template("dashboard/billing.html", active_page="billing")


@dashboard_bp.get("/analytics")
def analytics():
    return render_template("dashboard/analytics.html", active_page="analytics")


@dashboard_bp.get("/users")
def users():
    return render_template("dashboard/users.html", active_page="users")
