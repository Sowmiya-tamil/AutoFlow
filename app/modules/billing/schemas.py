"""Validation and safe serialization schemas for Module 4 (Billing & Analytics).

Uses Python Decimal for all monetary inputs and calculations.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.constants import PaymentMethod
from app.errors import AppError

TWO_DP = Decimal("0.01")


def to_decimal(value: Any, field: str, *, default: Decimal | None = None) -> Decimal:
    if value is None or value == "":
        if default is not None:
            return default.quantize(TWO_DP, rounding=ROUND_HALF_UP)
        raise AppError("VALIDATION_ERROR", f"'{field}' is required.", 400, {"field": field})
    if isinstance(value, bool):
        raise AppError("VALIDATION_ERROR", f"'{field}' must be a valid number.", 400, {"field": field})
    try:
        return Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be a valid decimal number.",
            400,
            {"field": field},
        ) from exc


def _require_dict(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise AppError("VALIDATION_ERROR", "Request body must be a JSON object.", 400)
    return payload


def _parse_int(value: Any, field: str, *, required: bool = False) -> int | None:
    if value is None or value == "":
        if required:
            raise AppError("VALIDATION_ERROR", f"'{field}' is required.", 400, {"field": field})
        return None
    if isinstance(value, bool):
        raise AppError("VALIDATION_ERROR", f"'{field}' must be an integer.", 400, {"field": field})
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise AppError("VALIDATION_ERROR", f"'{field}' must be an integer.", 400, {"field": field}) from exc
    if parsed < 1:
        raise AppError("VALIDATION_ERROR", f"'{field}' must be positive.", 400, {"field": field})
    return parsed


def _parse_datetime(value: Any, field: str) -> datetime | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise AppError("VALIDATION_ERROR", f"'{field}' must be an ISO-8601 date string.", 400, {"field": field})
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise AppError("VALIDATION_ERROR", f"'{field}' must be a valid ISO-8601 date string.", 400, {"field": field}) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


# ---------------------------------------------------------------------------
# Input validators
# ---------------------------------------------------------------------------

def validate_invoice_create(
    payload: Any,
    *,
    default_tax_rate: Decimal,
    job_card_id_override: int | None = None,
) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else ({} if payload is None else _require_dict(payload))
    job_card_id = (
        job_card_id_override
        if job_card_id_override is not None
        else _parse_int(data.get("job_card_id"), "job_card_id", required=True)
    )
    tax_rate = to_decimal(data.get("tax_rate"), "tax_rate", default=default_tax_rate)
    if tax_rate < Decimal("0.00") or tax_rate > Decimal("100.00"):
        raise AppError("VALIDATION_ERROR", "'tax_rate' must be between 0 and 100.", 400, {"field": "tax_rate"})
    discount_amount = to_decimal(data.get("discount_amount"), "discount_amount", default=Decimal("0.00"))
    if discount_amount < Decimal("0.00"):
        raise AppError("VALIDATION_ERROR", "'discount_amount' cannot be negative.", 400, {"field": "discount_amount"})
    return {
        "job_card_id": job_card_id,
        "tax_rate": tax_rate,
        "discount_amount": discount_amount,
        "due_at": _parse_datetime(data.get("due_at"), "due_at"),
    }


def validate_invoice_update(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    updates: dict[str, Any] = {}
    if "tax_rate" in data:
        tax_rate = to_decimal(data["tax_rate"], "tax_rate")
        if tax_rate < Decimal("0.00") or tax_rate > Decimal("100.00"):
            raise AppError("VALIDATION_ERROR", "'tax_rate' must be between 0 and 100.", 400, {"field": "tax_rate"})
        updates["tax_rate"] = tax_rate
    if "discount_amount" in data:
        discount = to_decimal(data["discount_amount"], "discount_amount")
        if discount < Decimal("0.00"):
            raise AppError("VALIDATION_ERROR", "'discount_amount' cannot be negative.", 400, {"field": "discount_amount"})
        updates["discount_amount"] = discount
    if "due_at" in data:
        updates["due_at"] = _parse_datetime(data["due_at"], "due_at")
    if not updates:
        raise AppError("VALIDATION_ERROR", "No valid fields provided for update.", 400)
    return updates


def validate_payment_create(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    amount = to_decimal(data.get("amount"), "amount")
    if amount <= Decimal("0.00"):
        raise AppError("VALIDATION_ERROR", "'amount' must be greater than 0.", 400, {"field": "amount"})

    method_raw = str(data.get("payment_method", PaymentMethod.CASH.value)).strip().lower()
    valid_methods = {m.value for m in PaymentMethod}
    if method_raw not in valid_methods:
        raise AppError(
            "VALIDATION_ERROR",
            f"'payment_method' must be one of: {', '.join(sorted(valid_methods))}.",
            400,
            {"field": "payment_method"},
        )

    reference_no = str(data.get("reference_no") or "").strip()
    if len(reference_no) > 80:
        raise AppError("VALIDATION_ERROR", "'reference_no' must be at most 80 characters.", 400, {"field": "reference_no"})

    return {
        "amount": amount,
        "payment_method": method_raw,
        "reference_no": reference_no or None,
        "paid_at": _parse_datetime(data.get("paid_at"), "paid_at"),
    }


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------

def serialize_payment(payment) -> dict[str, Any]:
    return {
        "id": payment.id,
        "invoice_id": payment.invoice_id,
        "invoice_number": payment.invoice.invoice_number if payment.invoice else None,
        "recorded_by_id": payment.recorded_by_id,
        "recorded_by": payment.recorded_by.full_name if payment.recorded_by else None,
        "amount": f"{Decimal(str(payment.amount)).quantize(TWO_DP):.2f}",
        "payment_method": payment.payment_method,
        "payment_status": payment.payment_status,
        "reference_no": payment.reference_no,
        "paid_at": _iso(payment.paid_at),
    }


def serialize_invoice(invoice, *, include_details: bool = False) -> dict[str, Any]:
    total = Decimal(str(invoice.total_amount)).quantize(TWO_DP)
    paid = Decimal(str(invoice.amount_paid)).quantize(TWO_DP)
    outstanding = max(Decimal("0.00"), (total - paid).quantize(TWO_DP))

    jc = invoice.job_card
    result = {
        "id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "job_card_id": invoice.job_card_id,
        "job_number": jc.job_number if jc else None,
        "branch_id": invoice.branch_id,
        "branch_name": invoice.branch.name if invoice.branch else None,
        "customer": (
            {
                "id": jc.customer.id,
                "full_name": jc.customer.full_name,
                "phone": jc.customer.phone,
            }
            if jc and jc.customer
            else None
        ),
        "vehicle": (
            {
                "id": jc.vehicle.id,
                "registration_no": jc.vehicle.registration_no,
                "make": jc.vehicle.make,
                "model": jc.vehicle.model,
            }
            if jc and jc.vehicle
            else None
        ),
        "subtotal": f"{Decimal(str(invoice.subtotal)).quantize(TWO_DP):.2f}",
        "tax_rate": f"{Decimal(str(invoice.tax_rate)).quantize(TWO_DP):.2f}",
        "tax_amount": f"{Decimal(str(invoice.tax_amount)).quantize(TWO_DP):.2f}",
        "discount_amount": f"{Decimal(str(invoice.discount_amount)).quantize(TWO_DP):.2f}",
        "total_amount": f"{total:.2f}",
        "amount_paid": f"{paid:.2f}",
        "outstanding_balance": f"{outstanding:.2f}",
        "status": invoice.status,
        "issued_at": _iso(invoice.issued_at),
        "due_at": _iso(invoice.due_at),
        "created_at": _iso(invoice.created_at),
        "updated_at": _iso(invoice.updated_at),
    }
    if include_details:
        result["items"] = [
            {
                "id": item.id,
                "item_type": item.item_type,
                "description": item.description,
                "quantity": f"{Decimal(str(item.quantity)).quantize(TWO_DP):.2f}",
                "unit_price": f"{Decimal(str(item.unit_price)).quantize(TWO_DP):.2f}",
                "line_total": f"{Decimal(str(item.line_total)).quantize(TWO_DP):.2f}",
            }
            for item in (jc.items if jc else [])
        ]
        result["payments"] = [serialize_payment(p) for p in invoice.payments]
    return result
