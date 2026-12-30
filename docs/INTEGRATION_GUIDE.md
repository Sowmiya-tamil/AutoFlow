# AutoFlow – Integration & Team Collaboration Guide

## Ownership Boundaries

| Member | Module | Folder | Feature Branch |
| :--- | :--- | :--- | :--- |
| Member 1 | Operations | `app/modules/operations/` | `feat/operations` |
| Member 2 | Auth & Real-Time Tracking | `app/modules/tracking/` | `feat/auth-tracking` |
| Member 3 | Frontend & Live Dashboard | `app/modules/dashboard/` | `feat/dashboard` |
| Member 4 | Billing & Multi-Branch Analytics | `app/modules/billing/` | `feat/billing-analytics` |

## Cross-Module Rules
1. Never instantiate another `SQLAlchemy`, `Migrate`, `LoginManager`, `CSRFProtect`, or `SocketIO` object. Always import from `app.extensions`.
2. Use Module 2's decorators (`role_required`, `branch_access_required`) on every protected endpoint.
3. Read job cards cross-module via Module 1's `services.py` helpers (`get_job_card_or_404`, `get_billable_job_card`).
4. Module 3 consumes `/api/v1/*` JSON endpoints via `AutoFlowAPI` (CSRF-aware) and updates UI via `AutoFlowSocket`.
5. Keep database migrations strictly coordinated on `main` using `flask --app run.py db migrate` / `upgrade`.
