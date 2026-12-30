# AutoFlow – Database Schema Reference

All models live in `app/models/` and share a single SQLite database (`db` in `app/extensions.py`) with `PRAGMA foreign_keys=ON` and `PRAGMA journal_mode=WAL`.

## Tables & Ownership

| Table | Owner | Notes |
| :--- | :--- | :--- |
| `branches` | Shared | Multi-branch anchor table |
| `roles` | Module 2 | RBAC role definitions |
| `users` | Module 2 | Staff accounts (`Flask-Login`, hashed passwords, optional `branch_id`) |
| `customers` | Module 1 | Supports **soft delete** (`is_deleted`, `deleted_at`) |
| `vehicles` | Module 1 | Supports **soft delete** (`is_deleted`, `deleted_at`) |
| `job_cards` | Module 1 (status mutated by Module 2) | Core workflow: `received` → `in_progress` → `ready_for_delivery` → `delivered` (plus optional internal statuses: `diagnosing`, `awaiting_parts`, `quality_check`, `cancelled`) |
| `job_card_items` | Module 1 | Labor/part line items (`ON DELETE CASCADE`) |
| `service_status_logs` | Module 2 | Immutable audit log of status changes |
| `service_notes` | Module 2 | Technician/advisor notes |
| `invoices` | Module 4 | One-to-one with `job_cards`; configurable `tax_rate` (defaults from `DEFAULT_TAX_RATE`) |
| `payments` | Module 4 | Partial/full payments against an invoice |

## Single Coordinated Migration Workflow

```bash
# Always pull latest main before generating a new migration
flask --app run.py db migrate -m "describe schema change"
flask --app run.py db upgrade
```
