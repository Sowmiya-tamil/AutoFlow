"""Invoice generation and payment recording services (Module 4).

All financial calculations use Python Decimal exclusively.
Real-time events reuse canonical emitters in app.modules.tracking.events and
fire only after successful database commits.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from app.constants import InvoiceStatus, PaymentStatus, RoleName
from app.errors import AppError
from app.extensions import db
from app.models.auth import User
from app.models.billing import Invoice, Payment
from app.models.operations import Customer, JobCard
from app.modules.operations.services import get_billable_job_card
from app.modules.tracking import events as tracking_events

TWO_DP = Decimal("0.01")
HUNDRED = Decimal("100.00")


def _assert_branch_access(user: User, branch_id: int) -> None:
    if not user.can_access_branch(branch_id):
        raise AppError("FORBIDDEN", "Access to this branch is denied.", 403)


def _generate_invoice_number() -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"INV-{year}-"
    latest = (
        db.session.query(Invoice.invoice_number)
        .filter(Invoice.invoice_number.like(f"{prefix}%"))
        .order_by(Invoice.id.desc())
        .first()
    )
    next_seq = 1
    if latest and latest[0]:
        suffix = latest[0].removeprefix(prefix)
        if suffix.isdigit():
            next_seq = int(suffix) + 1
    return f"{prefix}{next_seq:04d}"


def _generate_payment_reference() -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"PAY-{year}-"
    latest = (
        db.session.query(Payment.reference_no)
        .filter(Payment.reference_no.like(f"{prefix}%"))
        .order_by(Payment.id.desc())
        .first()
    )
    next_seq = 1
    if latest and latest[0]:
        suffix = latest[0].removeprefix(prefix)
        if suffix.isdigit():
            next_seq = int(suffix) + 1
    return f"{prefix}{next_seq:04d}"


def calculate_invoice_totals(
    subtotal: Decimal,
    tax_rate: Decimal,
    discount_amount: Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    """Compute (discount, tax_amount, total_amount) using strict Decimal math."""
    sub = subtotal.quantize(TWO_DP, rounding=ROUND_HALF_UP)
    disc = discount_amount.quantize(TWO_DP, rounding=ROUND_HALF_UP)
    rate = tax_rate.quantize(TWO_DP, rounding=ROUND_HALF_UP)

    if disc > sub:
        raise AppError(
            "VALIDATION_ERROR",
            "Discount amount cannot exceed invoice subtotal.",
            400,
            {"subtotal": f"{sub:.2f}", "discount_amount": f"{disc:.2f}"},
        )

    taxable = (sub - disc).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    tax_amount = (taxable * rate / HUNDRED).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    total_amount = (taxable + tax_amount).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    return disc, tax_amount, total_amount


def _parse_iso_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    raw = date_str.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", f"Invalid date filter: '{date_str}'.", 400) from exc


# ---------------------------------------------------------------------------
# Invoice services
# ---------------------------------------------------------------------------

def list_invoices(
    user: User,
    *,
    search: str | None = None,
    branch_id: int | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    per_page: int = 20,
):
    query = Invoice.query.join(JobCard, Invoice.job_card_id == JobCard.id).join(
        Customer, JobCard.customer_id == Customer.id
    )

    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(Invoice.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(Invoice.branch_id == user.branch_id)

    if status:
        query = query.filter(Invoice.status == status.strip().lower())

    dt_from = _parse_iso_date(date_from)
    if dt_from is not None:
        query = query.filter(Invoice.issued_at >= dt_from)

    dt_to = _parse_iso_date(date_to)
    if dt_to is not None:
        query = query.filter(Invoice.issued_at <= dt_to)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Invoice.invoice_number.ilike(pattern),
                JobCard.job_number.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
            )
        )

    return query.order_by(Invoice.created_at.desc(), Invoice.id.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )


def get_invoice_for_user(user: User, invoice_id: int) -> Invoice:
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice:
        raise AppError("NOT_FOUND", f"Invoice {invoice_id} was not found.", 404)
    _assert_branch_access(user, invoice.branch_id)
    return invoice


def create_invoice_from_job_card(user: User, data: dict[str, Any]) -> Invoice:
    job_card = get_billable_job_card(data["job_card_id"])
    _assert_branch_access(user, job_card.branch_id)

    existing = Invoice.query.filter_by(job_card_id=job_card.id).first()
    if existing:
        raise AppError(
            "CONFLICT",
            f"An invoice ({existing.invoice_number}) already exists for job card {job_card.job_number}.",
            409,
            {"existing_invoice_id": existing.id},
        )

    if not job_card.items:
        raise AppError(
            "VALIDATION_ERROR",
            "Cannot generate an invoice for a job card with no billable items.",
            400,
            {"job_card_id": job_card.id},
        )

    subtotal = sum(
        (Decimal(str(item.line_total)) for item in job_card.items),
        Decimal("0.00"),
    ).quantize(TWO_DP, rounding=ROUND_HALF_UP)

    discount, tax_amount, total_amount = calculate_invoice_totals(
        subtotal,
        data["tax_rate"],
        data["discount_amount"],
    )

    now = datetime.now(timezone.utc)
    due_at = data["due_at"] or (now + timedelta(days=7))

    invoice = Invoice(
        invoice_number=_generate_invoice_number(),
        job_card_id=job_card.id,
        branch_id=job_card.branch_id,
        subtotal=subtotal,
        tax_rate=data["tax_rate"],
        tax_amount=tax_amount,
        discount_amount=discount,
        total_amount=total_amount,
        amount_paid=Decimal("0.00"),
        status=InvoiceStatus.ISSUED.value,
        issued_at=now,
        due_at=due_at,
    )
    db.session.add(invoice)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError("CONFLICT", "Duplicate invoice for this job card.", 409) from exc

    tracking_events.emit_invoice_generated(
        invoice_id=invoice.id,
        invoice_number=invoice.invoice_number,
        job_card_id=invoice.job_card_id,
        branch_id=invoice.branch_id,
        total_amount=float(invoice.total_amount),
    )
    return invoice


def update_invoice(user: User, invoice_id: int, updates: dict[str, Any]) -> Invoice:
    invoice = get_invoice_for_user(user, invoice_id)

    if invoice.status in {InvoiceStatus.PAID.value, InvoiceStatus.VOID.value}:
        raise AppError(
            "CONFLICT",
            f"Cannot modify an invoice with status '{invoice.status}'.",
            409,
        )
    if Decimal(str(invoice.amount_paid)) > Decimal("0.00") and (
        "tax_rate" in updates or "discount_amount" in updates
    ):
        raise AppError(
            "CONFLICT",
            "Cannot modify invoice totals after payments have been recorded.",
            409,
        )

    tax_rate = updates.get("tax_rate", Decimal(str(invoice.tax_rate)))
    discount_amount = updates.get("discount_amount", Decimal(str(invoice.discount_amount)))
    discount, tax_amount, total_amount = calculate_invoice_totals(
        Decimal(str(invoice.subtotal)),
        tax_rate,
        discount_amount,
    )

    invoice.tax_rate = tax_rate
    invoice.discount_amount = discount
    invoice.tax_amount = tax_amount
    invoice.total_amount = total_amount
    if "due_at" in updates:
        invoice.due_at = updates["due_at"]

    db.session.commit()
    return invoice


def void_invoice(user: User, invoice_id: int) -> Invoice:
    invoice = get_invoice_for_user(user, invoice_id)
    if invoice.status == InvoiceStatus.VOID.value:
        raise AppError("CONFLICT", "Invoice is already void.", 409)
    if Decimal(str(invoice.amount_paid)) > Decimal("0.00"):
        raise AppError("CONFLICT", "Cannot void an invoice that has recorded payments.", 409)
    invoice.status = InvoiceStatus.VOID.value
    db.session.commit()
    return invoice


# ---------------------------------------------------------------------------
# Payment services
# ---------------------------------------------------------------------------

def list_invoice_payments(user: User, invoice_id: int) -> list[Payment]:
    invoice = get_invoice_for_user(user, invoice_id)
    return (
        Payment.query.filter_by(invoice_id=invoice.id)
        .order_by(Payment.paid_at.asc(), Payment.id.asc())
        .all()
    )


def list_payments(
    user: User,
    *,
    branch_id: int | None = None,
    method: str | None = None,
    page: int = 1,
    per_page: int = 20,
):
    query = Payment.query.join(Invoice, Payment.invoice_id == Invoice.id)

    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(Invoice.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(Invoice.branch_id == user.branch_id)

    if method:
        query = query.filter(Payment.payment_method == method.strip().lower())

    return query.order_by(Payment.paid_at.desc(), Payment.id.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )


def record_payment(user: User, invoice_id: int, data: dict[str, Any]) -> tuple[Payment, Invoice]:
    invoice = get_invoice_for_user(user, invoice_id)

    if invoice.status == InvoiceStatus.VOID.value:
        raise AppError("CONFLICT", "Cannot record payment against a void invoice.", 409)
    if invoice.status == InvoiceStatus.PAID.value:
        raise AppError("CONFLICT", "Invoice is already paid in full.", 409)

    total = Decimal(str(invoice.total_amount)).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    paid = Decimal(str(invoice.amount_paid)).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    amount = data["amount"].quantize(TWO_DP, rounding=ROUND_HALF_UP)
    outstanding = (total - paid).quantize(TWO_DP, rounding=ROUND_HALF_UP)

    if amount > outstanding:
        raise AppError(
            "OVERPAYMENT",
            f"Payment amount {amount:.2f} exceeds outstanding balance {outstanding:.2f}.",
            422,
            {"outstanding_balance": f"{outstanding:.2f}", "attempted_amount": f"{amount:.2f}"},
        )

    reference_no = data["reference_no"] or _generate_payment_reference()
    if Payment.query.filter_by(reference_no=reference_no).first():
        raise AppError(
            "CONFLICT",
            f"Payment reference '{reference_no}' has already been recorded.",
            409,
            {"field": "reference_no"},
        )

    new_paid = (paid + amount).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    new_status = (
        InvoiceStatus.PAID.value
        if new_paid == total
        else InvoiceStatus.PARTIALLY_PAID.value
    )

    payment = Payment(
        invoice_id=invoice.id,
        recorded_by_id=user.id,
        amount=amount,
        payment_method=data["payment_method"],
        payment_status=PaymentStatus.COMPLETED.value,
        reference_no=reference_no,
        paid_at=data["paid_at"] or datetime.now(timezone.utc),
    )

    invoice.amount_paid = new_paid
    invoice.status = new_status

    db.session.add(payment)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError(
            "CONFLICT",
            f"Payment reference '{reference_no}' has already been recorded.",
            409,
            {"field": "reference_no"},
        ) from exc

    tracking_events.emit_payment_recorded(
        payment_id=payment.id,
        invoice_id=invoice.id,
        job_card_id=invoice.job_card_id,
        branch_id=invoice.branch_id,
        amount=float(payment.amount),
        invoice_status=invoice.status,
    )
    return payment, invoice
