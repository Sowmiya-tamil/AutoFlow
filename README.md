# AutoFlow – Live Vehicle Service Tracker

Modular four-member Flask web application with a centralized SQLite database, role-based access control (`Flask-Login`), CSRF protection (`Flask-WTF`), real-time service tracking (`Flask-SocketIO`), Bootstrap 5 UI, and Docker support.

## Architecture Overview

| Module | Owner | Path | Responsibility |
| :--- | :--- | :--- | :--- |
| 1. Operations | Member 1 | `app/modules/operations/` | Customers (soft-delete), vehicles (soft-delete), job cards & line items |
| 2. Auth & Tracking | Member 2 | `app/modules/tracking/` | Authentication, RBAC, status transitions & permission-checked Socket.IO rooms |
| 3. Dashboard | Member 3 | `app/modules/dashboard/` | Bootstrap 5 UI & live dashboard (`Received → In Progress → Ready for Delivery → Delivered`) |
| 4. Billing & Analytics | Member 4 | `app/modules/billing/` | Invoices (configurable tax rate), payments & multi-branch analytics |

Shared core: `app/__init__.py` (single `create_app()` factory), `app/config.py`, `app/extensions.py`, `app/constants.py`, `app/errors.py`, `app/responses.py`, `app/sockets.py`, and centralized models in `app/models/`.

See also:
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API & Socket.IO Contracts](docs/API_CONTRACTS.md)
- [Integration Guide](docs/INTEGRATION_GUIDE.md)

## Quick Start (Local Python 3.12)

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env  # or cp .env.example .env

# Run coordinated database migrations & seed base roles/branch
flask --app run.py db upgrade
flask --app run.py seed-base

# Start development server with Flask-SocketIO
python run.py
```

Verify health endpoint: `http://127.0.0.1:5000/api/v1/health`

## Running Tests

```bash
pytest
```

## Production Security Notes
- Set `FLASK_CONFIG=production` with a strong `SECRET_KEY` (minimum 16 characters). Startup fails fast if unset or insecure.
- Set `SOCKETIO_CORS_ALLOWED_ORIGINS` to explicit trusted origin(s) — wildcard `*` is rejected in production.
- `SESSION_COOKIE_SECURE` defaults to `true` in production (use HTTPS; override to `false` only for local non-HTTPS testing).
- Apply coordinated migrations before starting: `flask --app run.py db upgrade` (includes `165e1f408fb0` adding the DB-level `UNIQUE` index on `payments.reference_no`).

## Running with Docker

```bash
docker compose up --build
```
The SQLite database persists in the `autoflow_instance` Docker volume (`/app/instance/autoflow.db`).
