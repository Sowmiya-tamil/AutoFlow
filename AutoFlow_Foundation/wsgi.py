"""Production WSGI entry point for AutoFlow (Gunicorn / Docker)."""

import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

config_name = os.getenv("FLASK_CONFIG", "production")
app = create_app(config_name)
