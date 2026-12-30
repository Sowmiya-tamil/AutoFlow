"""Validation and serialization schemas for Module 1 (Operations).

Uses the foundation's plain Python validation pattern (no extra dependencies)
and raises AppError('VALIDATION_ERROR', ..., 400) for invalid payloads.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.constants import ItemType, JobPriority
from app.errors import AppError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[+]?[0-9\-\s()]{7,25}$")
TWO_DP = Decimal("0.01")


def _require_dict(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise AppError("VALIDATION_ERROR", "Request body must be a JSON object.", 400)
    return payload


def _clean_str(value: Any, field: str, *, required: bool = False, max_len: int | None = None) -> str:
    if value is None:
        if required:
            raise AppError("VALIDATION_ERROR", f"'{field}' is required.", 400, {"field": field})
        return ""
    if not isinstance(value, str):
        raise AppError("VALIDATION_ERROR", f"'{field}' must be a string.", 400, {"field": field})
    cleaned = value.strip()
    if required and not cleaned:
        raise AppError("VALIDATION_ERROR", f"'{field}' cannot be empty.", 400, {"field": field})
    if max_len and len(cleaned) > max_len:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be at most {max_len} characters.",
            400,
            {"field": field},
        )
    return cleaned


def _parse_int(
    value: Any,
    field: str,
    *,
    required: bool = False,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int | None:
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
    if min_value is not None and parsed < min_value:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be at least {min_value}.",
            400,
            {"field": field},
        )
    if max_value is not None and parsed > max_value:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be at most {max_value}.",
            400,
            {"field": field},
        )
    return parsed


def _parse_decimal(
    value: Any,
    field: str,
    *,
    required: bool = False,
    min_value: Decimal | None = None,
    strictly_positive: bool = False,
) -> Decimal | None:
    if value is None or value == "":
        if required:
            raise AppError("VALIDATION_ERROR", f"'{field}' is required.", 400, {"field": field})
        return None
    if isinstance(value, bool):
        raise AppError("VALIDATION_ERROR", f"'{field}' must be a valid number.", 400, {"field": field})
    try:
        parsed = Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be a valid number.",
            400,
            {"field": field},
        ) from exc
    if strictly_positive and parsed <= Decimal("0"):
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be greater than 0.",
            400,
            {"field": field},
        )
    if min_value is not None and parsed < min_value:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be at least {min_value}.",
            400,
            {"field": field},
        )
    return parsed


def _parse_datetime(value: Any, field: str) -> datetime | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be an ISO-8601 date or datetime string.",
            400,
            {"field": field},
        )
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise AppError(
            "VALIDATION_ERROR",
            f"'{field}' must be a valid ISO-8601 date or datetime string.",
            400,
            {"field": field},
        ) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _normalize_email(value: Any) -> str | None:
    cleaned = _clean_str(value, "email", max_len=180)
    if not cleaned:
        return None
    if not EMAIL_RE.match(cleaned):
        raise AppError("VALIDATION_ERROR", "'email' must be a valid email address.", 400, {"field": "email"})
    return cleaned.lower()


def _normalize_phone(value: Any, *, required: bool = False) -> str | None:
    cleaned = _clean_str(value, "phone", required=required, max_len=25)
    if not cleaned:
        return None
    if not PHONE_RE.match(cleaned):
        raise AppError("VALIDATION_ERROR", "'phone' must be a valid phone number.", 400, {"field": "phone"})
    return cleaned


def _normalize_item_type(value: Any, *, required: bool = False) -> str | None:
    if value is None or value == "":
        if required:
            raise AppError("VALIDATION_ERROR", "'item_type' is required.", 400, {"field": "item_type"})
        return None
    raw = _clean_str(value, "item_type", required=required).lower()
    if raw == "labour":
        raw = ItemType.LABOR.value
    valid = {item.value for item in ItemType}
    if raw not in valid:
        raise AppError(
            "VALIDATION_ERROR",
            f"'item_type' must be one of: {', '.join(sorted(valid))} (or 'labour').",
            400,
            {"field": "item_type"},
        )
    return raw


def _normalize_priority(value: Any) -> str:
    raw = _clean_str(value, "priority").lower() or JobPriority.NORMAL.value
    valid = {p.value for p in JobPriority}
    if raw not in valid:
        raise AppError(
            "VALIDATION_ERROR",
            f"'priority' must be one of: {', '.join(sorted(valid))}.",
            400,
            {"field": "priority"},
        )
    return raw


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


# ---------------------------------------------------------------------------
# Input validators
# ---------------------------------------------------------------------------

def validate_customer_create(payload: Any, *, default_branch_id: int | None = None) -> dict[str, Any]:
    data = _require_dict(payload)
    branch_id = _parse_int(data.get("branch_id", default_branch_id), "branch_id", required=True, min_value=1)
    return {
        "branch_id": branch_id,
        "full_name": _clean_str(data.get("full_name"), "full_name", required=True, max_len=120),
        "phone": _normalize_phone(data.get("phone"), required=True),
        "email": _normalize_email(data.get("email")),
        "address": _clean_str(data.get("address"), "address", max_len=255),
    }


def validate_customer_update(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    updates: dict[str, Any] = {}
    if "full_name" in data:
        updates["full_name"] = _clean_str(data["full_name"], "full_name", required=True, max_len=120)
    if "phone" in data:
        updates["phone"] = _normalize_phone(data["phone"], required=True)
    if "email" in data:
        updates["email"] = _normalize_email(data["email"])
    if "address" in data:
        updates["address"] = _clean_str(data["address"], "address", max_len=255)
    if "branch_id" in data:
        updates["branch_id"] = _parse_int(data["branch_id"], "branch_id", required=True, min_value=1)
    if not updates:
        raise AppError("VALIDATION_ERROR", "No valid fields provided for update.", 400)
    return updates


def validate_vehicle_create(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    # Accept 'brand' as an alias for model column 'make'
    raw_make = data.get("make") if "make" in data else data.get("brand")
    raw_vin = _clean_str(data.get("vin"), "vin", max_len=50)
    max_year = datetime.now(timezone.utc).year + 1
    return {
        "customer_id": _parse_int(data.get("customer_id"), "customer_id", required=True, min_value=1),
        "registration_no": _clean_str(
            data.get("registration_no"),
            "registration_no",
            required=True,
            max_len=30,
        ).upper(),
        "make": _clean_str(raw_make, "make", required=True, max_len=60),
        "model": _clean_str(data.get("model"), "model", required=True, max_len=60),
        "year": _parse_int(data.get("year"), "year", min_value=1900, max_value=max_year),
        "color": _clean_str(data.get("color"), "color", max_len=40),
        "vin": raw_vin.upper() if raw_vin else None,
        "fuel_type": _clean_str(data.get("fuel_type"), "fuel_type", max_len=30).lower() or "petrol",
        "odometer_km": _parse_int(data.get("odometer_km", 0), "odometer_km", min_value=0) or 0,
    }


def validate_vehicle_update(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    max_year = datetime.now(timezone.utc).year + 1
    updates: dict[str, Any] = {}
    if "customer_id" in data:
        updates["customer_id"] = _parse_int(data["customer_id"], "customer_id", required=True, min_value=1)
    if "registration_no" in data:
        updates["registration_no"] = _clean_str(
            data["registration_no"],
            "registration_no",
            required=True,
            max_len=30,
        ).upper()
    if "make" in data or "brand" in data:
        raw_make = data.get("make") if "make" in data else data.get("brand")
        updates["make"] = _clean_str(raw_make, "make", required=True, max_len=60)
    if "model" in data:
        updates["model"] = _clean_str(data["model"], "model", required=True, max_len=60)
    if "year" in data:
        updates["year"] = _parse_int(data["year"], "year", min_value=1900, max_value=max_year)
    if "color" in data:
        updates["color"] = _clean_str(data["color"], "color", max_len=40)
    if "vin" in data:
        raw_vin = _clean_str(data["vin"], "vin", max_len=50)
        updates["vin"] = raw_vin.upper() if raw_vin else None
    if "fuel_type" in data:
        updates["fuel_type"] = _clean_str(data["fuel_type"], "fuel_type", required=True, max_len=30).lower()
    if "odometer_km" in data:
        updates["odometer_km"] = _parse_int(data["odometer_km"], "odometer_km", required=True, min_value=0)
    if not updates:
        raise AppError("VALIDATION_ERROR", "No valid fields provided for update.", 400)
    return updates


def validate_job_card_create(payload: Any, *, default_branch_id: int | None = None) -> dict[str, Any]:
    data = _require_dict(payload)
    if "status" in data:
        raise AppError(
            "VALIDATION_ERROR",
            "Initial job card status is always 'received' and cannot be set manually.",
            400,
            {"field": "status"},
        )
    complaint = (
        data.get("complaint_summary")
        if "complaint_summary" in data
        else data.get("service_description", data.get("description", ""))
    )
    return {
        "branch_id": _parse_int(data.get("branch_id", default_branch_id), "branch_id", required=True, min_value=1),
        "customer_id": _parse_int(data.get("customer_id"), "customer_id", required=True, min_value=1),
        "vehicle_id": _parse_int(data.get("vehicle_id"), "vehicle_id", required=True, min_value=1),
        "assigned_mechanic_id": _parse_int(data.get("assigned_mechanic_id"), "assigned_mechanic_id", min_value=1),
        "priority": _normalize_priority(data.get("priority")),
        "bay_number": _clean_str(data.get("bay_number"), "bay_number", max_len=20) or None,
        "complaint_summary": _clean_str(complaint, "complaint_summary", required=True, max_len=4000),
        "estimated_completion": _parse_datetime(data.get("estimated_completion"), "estimated_completion"),
    }


def validate_job_card_update(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    if "status" in data:
        raise AppError(
            "FORBIDDEN_OPERATION",
            "Job card status transitions are managed by the Tracking module (/api/v1/tracking/job-cards/<id>/status).",
            422,
            {"field": "status"},
        )
    updates: dict[str, Any] = {}
    if "assigned_mechanic_id" in data:
        updates["assigned_mechanic_id"] = _parse_int(
            data["assigned_mechanic_id"],
            "assigned_mechanic_id",
            min_value=1,
        )
    if "priority" in data:
        updates["priority"] = _normalize_priority(data["priority"])
    if "bay_number" in data:
        updates["bay_number"] = _clean_str(data["bay_number"], "bay_number", max_len=20) or None
    if "complaint_summary" in data or "service_description" in data or "description" in data:
        complaint = (
            data.get("complaint_summary")
            if "complaint_summary" in data
            else data.get("service_description", data.get("description"))
        )
        updates["complaint_summary"] = _clean_str(
            complaint,
            "complaint_summary",
            required=True,
            max_len=4000,
        )
    if "estimated_completion" in data:
        updates["estimated_completion"] = _parse_datetime(
            data["estimated_completion"],
            "estimated_completion",
        )
    if not updates:
        raise AppError("VALIDATION_ERROR", "No valid fields provided for update.", 400)
    return updates


def validate_job_card_item_create(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    return {
        "item_type": _normalize_item_type(data.get("item_type", ItemType.LABOR.value), required=True),
        "description": _clean_str(data.get("description"), "description", required=True, max_len=255),
        "quantity": _parse_decimal(
            data.get("quantity", "1.00"),
            "quantity",
            required=True,
            strictly_positive=True,
        ),
        "unit_price": _parse_decimal(
            data.get("unit_price"),
            "unit_price",
            required=True,
            min_value=Decimal("0.00"),
        ),
    }


def validate_job_card_item_update(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    updates: dict[str, Any] = {}
    if "item_type" in data:
        updates["item_type"] = _normalize_item_type(data["item_type"], required=True)
    if "description" in data:
        updates["description"] = _clean_str(data["description"], "description", required=True, max_len=255)
    if "quantity" in data:
        updates["quantity"] = _parse_decimal(data["quantity"], "quantity", required=True, strictly_positive=True)
    if "unit_price" in data:
        updates["unit_price"] = _parse_decimal(
            data["unit_price"],
            "unit_price",
            required=True,
            min_value=Decimal("0.00"),
        )
    if not updates:
        raise AppError("VALIDATION_ERROR", "No valid fields provided for update.", 400)
    return updates


# ---------------------------------------------------------------------------
# Serializers (never expose password_hash or sensitive user fields)
# ---------------------------------------------------------------------------

def serialize_user_summary(user) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "id": user.id,
        "full_name": user.full_name,
        "role": user.role_name,
        "branch_id": user.branch_id,
    }


def serialize_customer(customer, *, include_vehicles: bool = False) -> dict[str, Any]:
    result = {
        "id": customer.id,
        "branch_id": customer.branch_id,
        "full_name": customer.full_name,
        "phone": customer.phone,
        "email": customer.email,
        "address": customer.address,
        "is_deleted": customer.is_deleted,
        "deleted_at": _iso(customer.deleted_at),
        "created_at": _iso(customer.created_at),
        "updated_at": _iso(customer.updated_at),
    }
    if include_vehicles:
        vehicles = customer.vehicles.filter_by(is_deleted=False).order_by(None).all()
        result["vehicles"] = [serialize_vehicle(v) for v in vehicles]
    return result


def serialize_vehicle(vehicle, *, include_customer: bool = False) -> dict[str, Any]:
    result = {
        "id": vehicle.id,
        "customer_id": vehicle.customer_id,
        "registration_no": vehicle.registration_no,
        "make": vehicle.make,
        "brand": vehicle.make,
        "model": vehicle.model,
        "year": vehicle.year,
        "color": vehicle.color,
        "vin": vehicle.vin,
        "fuel_type": vehicle.fuel_type,
        "odometer_km": vehicle.odometer_km,
        "is_deleted": vehicle.is_deleted,
        "deleted_at": _iso(vehicle.deleted_at),
        "created_at": _iso(vehicle.created_at),
        "updated_at": _iso(vehicle.updated_at),
    }
    if include_customer and vehicle.customer is not None:
        result["customer"] = {
            "id": vehicle.customer.id,
            "full_name": vehicle.customer.full_name,
            "phone": vehicle.customer.phone,
            "email": vehicle.customer.email,
            "branch_id": vehicle.customer.branch_id,
        }
    return result


def serialize_job_card_item(item) -> dict[str, Any]:
    return {
        "id": item.id,
        "job_card_id": item.job_card_id,
        "item_type": item.item_type,
        "description": item.description,
        "quantity": float(item.quantity),
        "unit_price": float(item.unit_price),
        "line_total": float(item.line_total),
        "total_amount": float(item.line_total),
        "created_at": _iso(item.created_at),
        "updated_at": _iso(item.updated_at),
    }


def serialize_job_card(job_card, *, include_items: bool = False) -> dict[str, Any]:
    items_total = sum((Decimal(str(i.line_total)) for i in job_card.items), Decimal("0.00")).quantize(TWO_DP)
    result = {
        "id": job_card.id,
        "job_number": job_card.job_number,
        "branch_id": job_card.branch_id,
        "customer_id": job_card.customer_id,
        "vehicle_id": job_card.vehicle_id,
        "assigned_mechanic_id": job_card.assigned_mechanic_id,
        "created_by_id": job_card.created_by_id,
        "status": job_card.status,
        "priority": job_card.priority,
        "bay_number": job_card.bay_number,
        "complaint_summary": job_card.complaint_summary,
        "estimated_completion": _iso(job_card.estimated_completion),
        "completed_at": _iso(job_card.completed_at),
        "delivered_at": _iso(job_card.delivered_at),
        "items_subtotal": float(items_total),
        "created_at": _iso(job_card.created_at),
        "updated_at": _iso(job_card.updated_at),
        "customer": (
            {
                "id": job_card.customer.id,
                "full_name": job_card.customer.full_name,
                "phone": job_card.customer.phone,
            }
            if job_card.customer is not None
            else None
        ),
        "vehicle": (
            {
                "id": job_card.vehicle.id,
                "registration_no": job_card.vehicle.registration_no,
                "make": job_card.vehicle.make,
                "model": job_card.vehicle.model,
            }
            if job_card.vehicle is not None
            else None
        ),
        "assigned_mechanic": serialize_user_summary(job_card.assigned_mechanic),
        "created_by": serialize_user_summary(job_card.created_by),
    }
    if include_items:
        result["items"] = [serialize_job_card_item(item) for item in job_card.items]
    return result
