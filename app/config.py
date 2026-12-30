"""Centralized configuration classes for AutoFlow.

All modules share this single database and runtime configuration.
Do not define separate SQLAlchemy URIs inside individual modules.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"


def _resolve_database_url(default_name: str = "autoflow.db") -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(INSTANCE_DIR / default_name).as_posix()}"


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-secret-change-me")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "connect_args": {"check_same_thread": False, "timeout": 15},
    }

    # Session cookies (shared by Bootstrap UI and Flask-SocketIO)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Flask-SocketIO
    SOCKETIO_ASYNC_MODE = os.getenv("SOCKETIO_ASYNC_MODE", "threading")
    SOCKETIO_CORS_ALLOWED_ORIGINS = os.getenv("SOCKETIO_CORS_ALLOWED_ORIGINS", "*")

    # Shared application defaults
    APP_NAME = "AutoFlow"
    APP_VERSION = "0.1.0"
    DEFAULT_TAX_RATE = float(os.getenv("DEFAULT_TAX_RATE", "18.0"))
    DEFAULT_PAGE_SIZE = int(os.getenv("DEFAULT_PAGE_SIZE", "20"))
    MAX_PAGE_SIZE = int(os.getenv("MAX_PAGE_SIZE", "100"))


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = _resolve_database_url("autoflow.db")


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {"check_same_thread": False},
    }
    WTF_CSRF_ENABLED = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    SECRET_KEY = os.getenv("SECRET_KEY")
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"
    SOCKETIO_CORS_ALLOWED_ORIGINS = os.getenv("SOCKETIO_CORS_ALLOWED_ORIGINS", "")
    SQLALCHEMY_DATABASE_URI = _resolve_database_url("autoflow.db")

    @classmethod
    def validate(cls) -> None:
        secret = cls.SECRET_KEY or os.getenv("SECRET_KEY") or ""
        cors = cls.SOCKETIO_CORS_ALLOWED_ORIGINS if cls.SOCKETIO_CORS_ALLOWED_ORIGINS != "" else os.getenv("SOCKETIO_CORS_ALLOWED_ORIGINS", "")
        if (
            not secret
            or secret == "dev-only-insecure-secret-change-me"
            or len(secret) < 16
        ):
            raise RuntimeError(
                "ProductionConfig requires a strong SECRET_KEY environment variable (min 16 characters)."
            )
        if cors.strip() == "*":
            raise RuntimeError(
                "ProductionConfig forbids wildcard '*' for SOCKETIO_CORS_ALLOWED_ORIGINS."
            )
        cls.SECRET_KEY = secret
        cls.SOCKETIO_CORS_ALLOWED_ORIGINS = cors


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
