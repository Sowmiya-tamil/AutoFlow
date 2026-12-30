# Module 2: Authentication, Role Management and Real-Time Service Tracking

- **Owner**: Member 2
- **Branch**: `feat/auth-tracking`
- **Blueprints**: `auth_bp`, `tracking_bp` (`/api/v1`)
- **Database Models**: `Role`, `User`, `ServiceStatusLog`, `ServiceNote` (in `app/models/auth.py`, `app/models/tracking.py`)

## Responsibilities
- Session-cookie login/logout/me via `Flask-Login`
- Staff user & role administration (branch-scoped for `branch_manager`)
- Enforcing `ALLOWED_STATUS_TRANSITIONS` (`received` → `in_progress` → `ready_for_delivery` → `delivered`, plus optional internal statuses)
- Maintaining immutable `service_status_logs` and `service_notes`
- Permission-checked Socket.IO rooms (`events.py`) and live event broadcasts

## Integration Contracts
- Provides `role_required` and `branch_access_required` in `decorators.py` for Modules 1, 3, and 4.
- Reads job cards via Module 1's `operations.services.get_job_card_or_404()`.
- Emits `job_card.status_changed` and `job_card.note_added` to authorized Socket.IO rooms.

## Testing
```bash
pytest tests/test_tracking.py
```
