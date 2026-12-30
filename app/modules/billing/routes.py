"""REST API routes for Module 4 (Billing, Payments & Multi-Branch Analytics)."""

from decimal import Decimal

from flask import current_app, request
from flask_login import current_user

from app.constants import RoleName
from app.errors import AppError
from app.modules.billing import analytics, billing_bp, schemas, services
from app.modules.tracking.decorators import role_required
from app.responses import get_pagination_params, pagination_meta, success_response


def _optional_int_query(name: str) -> int | None:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            f"Query parameter '{name}' must be an integer.",
            400,
            {"field": name},
        ) from exc


def _default_tax_rate() -> Decimal:
    return Decimal(str(current_app.config.get("DEFAULT_TAX_RATE", "18.0")))


# ---------------------------------------------------------------------------
# Invoices
# ---------------------------------------------------------------------------

@billing_bp.get("/invoices")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER, RoleName.SERVICE_ADVISOR)
def list_invoices():
    page, per_page = get_pagination_params()
    pagination = services.list_invoices(
        current_user,
        search=request.args.get("q"),
        branch_id=_optional_int_query("branch_id"),
        status=request.args.get("status"),
        date_from=request.args.get("from"),
        date_to=request.args.get("to"),
        page=page,
        per_page=per_page,
    )
    return success_response(
        data=[schemas.serialize_invoice(inv) for inv in pagination.items],
        meta=pagination_meta(pagination),
    )


@billing_bp.post("/invoices")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER, RoleName.SERVICE_ADVISOR)
def create_invoice():
    data = schemas.validate_invoice_create(
        request.get_json(silent=True),
        default_tax_rate=_default_tax_rate(),
    )
    invoice = services.create_invoice_from_job_card(current_user, data)
    return success_response(
        data=schemas.serialize_invoice(invoice, include_details=True),
        message="Invoice generated successfully.",
        status_code=201,
    )


@billing_bp.post("/invoices/from-job-card/<int:job_card_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER, RoleName.SERVICE_ADVISOR)
def create_invoice_from_job(job_card_id: int):
    data = schemas.validate_invoice_create(
        request.get_json(silent=True),
        default_tax_rate=_default_tax_rate(),
        job_card_id_override=job_card_id,
    )
    invoice = services.create_invoice_from_job_card(current_user, data)
    return success_response(
        data=schemas.serialize_invoice(invoice, include_details=True),
        message="Invoice generated successfully.",
        status_code=201,
    )


@billing_bp.get("/invoices/<int:invoice_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER, RoleName.SERVICE_ADVISOR)
def get_invoice(invoice_id: int):
    invoice = services.get_invoice_for_user(current_user, invoice_id)
    return success_response(data=schemas.serialize_invoice(invoice, include_details=True))


@billing_bp.patch("/invoices/<int:invoice_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER)
def update_invoice(invoice_id: int):
    updates = schemas.validate_invoice_update(request.get_json(silent=True))
    invoice = services.update_invoice(current_user, invoice_id, updates)
    return success_response(
        data=schemas.serialize_invoice(invoice, include_details=True),
        message="Invoice updated successfully.",
    )


@billing_bp.post("/invoices/<int:invoice_id>/void")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def void_invoice(invoice_id: int):
    invoice = services.void_invoice(current_user, invoice_id)
    return success_response(
        data=schemas.serialize_invoice(invoice, include_details=True),
        message="Invoice voided successfully.",
    )


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

@billing_bp.get("/invoices/<int:invoice_id>/payments")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER, RoleName.SERVICE_ADVISOR)
def list_invoice_payments(invoice_id: int):
    payments = services.list_invoice_payments(current_user, invoice_id)
    return success_response(data=[schemas.serialize_payment(p) for p in payments])


@billing_bp.post("/invoices/<int:invoice_id>/payments")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER)
def record_payment(invoice_id: int):
    data = schemas.validate_payment_create(request.get_json(silent=True))
    payment, invoice = services.record_payment(current_user, invoice_id, data)
    return success_response(
        data={
            "payment": schemas.serialize_payment(payment),
            "invoice": schemas.serialize_invoice(invoice),
        },
        message="Payment recorded successfully.",
        status_code=201,
    )


@billing_bp.get("/payments")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.CASHIER)
def list_payments():
    page, per_page = get_pagination_params()
    pagination = services.list_payments(
        current_user,
        branch_id=_optional_int_query("branch_id"),
        method=request.args.get("method"),
        page=page,
        per_page=per_page,
    )
    return success_response(
        data=[schemas.serialize_payment(p) for p in pagination.items],
        meta=pagination_meta(pagination),
    )


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@billing_bp.get("/analytics/summary")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def analytics_summary():
    data = analytics.get_summary(current_user, branch_id=_optional_int_query("branch_id"))
    return success_response(data=data)


@billing_bp.get("/analytics/branches")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def analytics_branches():
    data = analytics.get_branch_analytics(current_user)
    return success_response(data=data)


@billing_bp.get("/analytics/revenue-trend")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def analytics_revenue_trend():
    period = request.args.get("period", "daily")
    days = _optional_int_query("days") or 30
    data = analytics.get_revenue_trend(
        current_user,
        branch_id=_optional_int_query("branch_id"),
        period=period,
        days=days,
    )
    return success_response(data=data)


@billing_bp.get("/analytics/service-metrics")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def analytics_service_metrics():
    data = analytics.get_service_metrics(current_user, branch_id=_optional_int_query("branch_id"))
    return success_response(data=data)


@billing_bp.get("/analytics/payment-methods")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def analytics_payment_methods():
    data = analytics.get_payment_method_breakdown(
        current_user,
        branch_id=_optional_int_query("branch_id"),
    )
    return success_response(data=data)
