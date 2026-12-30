"""Centralized Flask extension instances.

All modules MUST import `db`, `migrate`, `login_manager`, and `socketio`
from this module. Never instantiate duplicates inside a module package.
"""

from flask_login import LoginManager
from flask_migrate import Migrate
from flask_socketio import SocketIO
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()
socketio = SocketIO()

login_manager.login_view = "dashboard.login"
login_manager.login_message = "Please sign in to access AutoFlow."
login_manager.login_message_category = "warning"
