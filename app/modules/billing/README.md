# Module 4: Billing, Payments and Multi-Branch Analytics

- **Owner**: Member 4
- **Branch**: `feat/billing-analytics`
- **Blueprint**: `billing_bp` (`/api/v1`)
- **Database Models**: `Invoice`, `Payment` (in `app/models/billing.py`)

## Responsibilities
- Generate one-to-one invoices from job card line items using configurable `DEFAULT_TAX_RATE` (overridable per invoice)
- Record partial/full payments and recalculate invoice status automatically
- Provide multi-branch analytics & KPI endpoints (revenue, open jobs, turnaround time, unpaid balances)
- Emit `invoice.generated` and `payment.recorded` via `app.sockets.emit_branch_event`

## Integration Contracts
- Fetches billable job card items via Module 1's `operations.services.get_billable_job_card()`.
- Uses Module 2 decorators (`@role_required`, `@branch_access_required`).
- Scopes analytics strictly to the user's branch for `branch_manager` and allows global cross-branch views for `admin`.

## Testing
```bash
pytest tests/test_billing.py
```
