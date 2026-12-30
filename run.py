"""Local development entry point for AutoFlow (single Socket.IO runner)."""

import os

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402
from app.extensions import socketio  # noqa: E402

config_name = os.getenv("FLASK_CONFIG", "development")
app = create_app(config_name)

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    debug = app.config.get("DEBUG", False)
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=debug)
