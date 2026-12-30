"""AutoFlow centralized Flask application factory."""

import sqlite3
from pathlib import Path

from flask import Flask
from sqlalchemy import event, text
from sqlalchemy.engine import Engine

from app.cli import register_cli_commands
from app.config import CONFIG_MAP
from app.errors import register_error_handlers
from app.extensions import csrf, db, login_manager, migrate, socketio
from app.responses import error_response, success_response
from app.sockets import register_socket_handlers


@event.listens_for(Engine, "connect")
def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    """Enforce foreign keys and WAL concurrency on every SQLite connection."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


def _ensure_instance_dir(app: Flask) -> None:
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)


def _register_blueprints(app: Flask) -> None:
    from app.modules.billing import billing_bp
    from app.modules.dashboard import dashboard_bp
    from app.modules.operations import operations_bp
    from app.modules.tracking import auth_bp, tracking_bp

    app.register_blueprint(operations_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1")
    app.register_blueprint(tracking_bp, url_prefix="/api/v1")
    app.register_blueprint(billing_bp, url_prefix="/api/v1")
    app.register_blueprint(dashboard_bp)


def _register_health_route(app: Flask) -> None:
    @app.get("/api/v1/health")
    def health_check():
        try:
            db.session.execute(text("SELECT 1"))
            return success_response(
                data={
                    "service": app.config["APP_NAME"],
                    "version": app.config["APP_VERSION"],
                    "database": "connected",
                    "socketio_async_mode": app.config["SOCKETIO_ASYNC_MODE"],
                },
                message="AutoFlow is running.",
            )
        except Exception as exc:
            app.logger.error("Health check DB error: %s", exc)
            return error_response("DB_UNAVAILABLE", "Database connection failed.", 503)


def _register_user_loader() -> None:
    from app.models.auth import User

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None


def create_app(config_name: str = "development") -> Flask:
    """Create and configure the single AutoFlow Flask application instance."""
    config_cls = CONFIG_MAP.get(config_name, CONFIG_MAP["development"])
    if hasattr(config_cls, "validate"):
        config_cls.validate()

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)
    _ensure_instance_dir(app)

    # Initialize shared extensions (single instances)
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    socketio.init_app(
        app,
        async_mode=app.config["SOCKETIO_ASYNC_MODE"],
        cors_allowed_origins=app.config["SOCKETIO_CORS_ALLOWED_ORIGINS"],
    )

    # Import all centralized models so SQLAlchemy/Alembic discover every table
    with app.app_context():
        from app import models  # noqa: F401

    _register_user_loader()
    _register_health_route(app)
    _register_blueprints(app)
    register_error_handlers(app)
    register_socket_handlers()
    register_cli_commands(app)

    return app
