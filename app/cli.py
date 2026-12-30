"""Shared Flask CLI commands for database initialization and base seeding."""

import click
from flask import Flask

from app.constants import RoleName
from app.extensions import db
from app.models.auth import Role
from app.models.branch import Branch


def register_cli_commands(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db() -> None:
        """Create all tables defined in the centralized models package."""
        db.create_all()
        click.echo("AutoFlow database tables created.")

    @app.cli.command("seed-base")
    def seed_base() -> None:
        """Seed default RBAC roles and a sample branch (idempotent)."""
        role_descriptions = {
            RoleName.ADMIN: "Global system administrator across all branches",
            RoleName.BRANCH_MANAGER: "Manages operations, staff, and analytics for a branch",
            RoleName.SERVICE_ADVISOR: "Creates job cards and manages customer intake",
            RoleName.MECHANIC: "Updates repair progress, notes, and status",
            RoleName.CASHIER: "Generates invoices and records customer payments",
        }
        for role_name, description in role_descriptions.items():
            if not Role.query.filter_by(name=role_name.value).first():
                db.session.add(Role(name=role_name.value, description=description))

        if not Branch.query.filter_by(code="HQ-01").first():
            db.session.add(
                Branch(
                    code="HQ-01",
                    name="AutoFlow Central",
                    city="Bengaluru",
                    address="100 Main Service Road",
                    phone="+91-00000-00000",
                    is_active=True,
                )
            )

        db.session.commit()
        click.echo("Base roles and default branch seeded.")
