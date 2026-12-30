# Module 3: Frontend and Live Dashboard

- **Owner**: Member 3
- **Branch**: `feat/dashboard`
- **Blueprint**: `dashboard_bp` (`/`)
- **Shared Assets**: Extends `app/templates/layouts/base.html`, uses `app/static/js/api.js` (CSRF-aware fetch wrapper) and `app/static/js/socket.js`

## Responsibilities
- Bootstrap 5 responsive UI for Login, Overview, Live Service Board, Customers, Vehicles, Job Cards, Billing, and Analytics
- Real-time DOM updates driven by Socket.IO events (`job_card.*`, `invoice.generated`, `payment.recorded`)
- Display primary workflow stages cleanly: **Received → In Progress → Ready for Delivery → Delivered**

## Integration Contracts
- Consumes REST endpoints from Modules 1, 2, and 4 via `/api/v1/*` — do **not** run direct SQLAlchemy queries in templates or view routes.
- Always sends the CSRF token header (`X-CSRFToken`) on state-changing requests via `window.AutoFlowAPI`.

## Testing
```bash
pytest tests/test_dashboard.py
```
