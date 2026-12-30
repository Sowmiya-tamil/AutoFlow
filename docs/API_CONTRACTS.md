# AutoFlow – REST API & Socket.IO Contracts

- **Base URL**: `/api/v1`
- **Auth**: Session cookie (`Flask-Login`, `HttpOnly`, `SameSite=Lax`)
- **CSRF**: All state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) must send `X-CSRFToken` (handled automatically by `app/static/js/api.js`).

## Response Envelope

Success:
```json
{ "success": true, "message": "...", "data": {}, "meta": { "page": 1, "per_page": 20, "total": 1, "pages": 1 } }
```

Error:
```json
{ "success": false, "error": { "code": "ERROR_CODE", "message": "...", "details": {} } }
```

## Shared Endpoint
- `GET /api/v1/health` — Public health & DB connectivity check.

## Module Endpoints
- **Module 1 (`operations`)**: `/customers`, `/vehicles`, `/job-cards`, `/job-cards/<id>/items`
- **Module 2 (`tracking`)**: `/auth/login`, `/auth/logout`, `/auth/me`, `/roles`, `/users`, `/branches`, `/tracking/board`, `/tracking/job-cards/<id>/status`, `/tracking/job-cards/<id>/timeline`, `/tracking/job-cards/<id>/notes`
- **Module 4 (`billing`)**: `/invoices`, `/invoices/from-job-card/<job_card_id>`, `/invoices/<id>`, `/invoices/<id>/void`, `/payments`, `/invoices/<id>/payments`, `/analytics/summary`, `/analytics/branches`, `/analytics/revenue-trend`, `/analytics/service-metrics`

## Socket.IO Events (Namespace `/`)
- Client → Server: `join_branch`, `leave_branch`, `join_job` (all authenticated & permission-checked server-side)
- Server → Client: `job_card.created`, `job_card.updated`, `job_card.status_changed`, `job_card.note_added`, `invoice.generated`, `payment.recorded`
