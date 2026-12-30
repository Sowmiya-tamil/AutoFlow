# Module 1: Customer, Vehicle and Job Card Management

- **Owner**: Member 1
- **Branch**: `feat/operations`
- **Blueprint**: `operations_bp` (`/api/v1`)
- **Database Models**: `Customer`, `Vehicle`, `JobCard`, `JobCardItem` (in `app/models/operations.py`)

## Responsibilities
- Customer CRUD with **soft-delete** (`is_deleted`, `deleted_at`)
- Vehicle registration, odometer updates, service history & **soft-delete**
- Job card creation, metadata edits, and labor/part line items
- Emit `job_card.created` and `job_card.updated` via `app.sockets.emit_branch_event` / `emit_job_event`

## Integration Contracts
- Uses Module 2 decorators (`@login_required`, `@role_required`, `@branch_access_required`).
- Exposes `get_job_card_or_404()` and `get_billable_job_card()` in `services.py`.
- Does **not** mutate `job_card.status` directly after creation (delegated to Module 2).
- Blocks deleting `job_card_items` when an associated `Invoice` is `paid` or `void`.

## Testing
```bash
pytest tests/test_operations.py
```
