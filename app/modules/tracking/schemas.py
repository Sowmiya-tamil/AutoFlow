"""Validation and serialization schemas for Module 2 (Auth, RBAC & Tracking)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.constants import JobCardStatus, RoleName
from app.errors import AppError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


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


def _parse_int(value: Any, field: str, *, required: bool = False, min_value: int | None = None) -> int | None:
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
    return parsed


def _parse_bool(value: Any, field: str, *, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    raise AppError("VALIDATION_ERROR", f"'{field}' must be a boolean.", 400, {"field": field})


def _normalize_email(value: Any, *, required: bool = True) -> str:
    cleaned = _clean_str(value, "email", required=required, max_len=180).lower()
    if cleaned and not EMAIL_RE.match(cleaned):
        raise AppError("VALIDATION_ERROR", "'email' must be a valid email address.", 400, {"field": "email"})
    return cleaned


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt is not None else None


# ---------------------------------------------------------------------------
# Input validators
# ---------------------------------------------------------------------------

def validate_login(payload: Any) -> dict[str, str]:
    data = _require_dict(payload)
    email = _normalize_email(data.get("email"), required=True)
    password = data.get("password")
    if not isinstance(password, str) or not password:
        raise AppError("VALIDATION_ERROR", "'password' is required.", 400, {"field": "password"})
    return {"email": email, "password": password}


def validate_user_create(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    role_name = _clean_str(data.get("role"), "role", required=True, max_len=40).lower()
    valid_roles = {r.value for r in RoleName}
    if role_name not in valid_roles:
        raise AppError(
            "VALIDATION_ERROR",
            f"'role' must be one of: {', '.join(sorted(valid_roles))}.",
            400,
            {"field": "role"},
        )
    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        raise AppError(
            "VALIDATION_ERROR",
            "'password' must be at least 8 characters long.",
            400,
            {"field": "password"},
        )
    return {
        "full_name": _clean_str(data.get("full_name"), "full_name", required=True, max_len=120),
        "email": _normalize_email(data.get("email"), required=True),
        "password": password,
        "role": role_name,
        "branch_id": _parse_int(data.get("branch_id"), "branch_id", min_value=1),
        "is_active": _parse_bool(data.get("is_active"), "is_active", default=True),
    }


def validate_user_update(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    updates: dict[str, Any] = {}
    if "full_name" in data:
        updates["full_name"] = _clean_str(data["full_name"], "full_name", required=True, max_len=120)
    if "role" in data:
        role_name = _clean_str(data["role"], "role", required=True, max_len=40).lower()
        valid_roles = {r.value for r in RoleName}
        if role_name not in valid_roles:
            raise AppError(
                "VALIDATION_ERROR",
                f"'role' must be one of: {', '.join(sorted(valid_roles))}.",
                400,
                {"field": "role"},
            )
        updates["role"] = role_name
    if "branch_id" in data:
        updates["branch_id"] = _parse_int(data["branch_id"], "branch_id", min_value=1)
    if "is_active" in data:
        updates["is_active"] = _parse_bool(data["is_active"], "is_active")
    if "password" in data:
        pwd = data["password"]
        if not isinstance(pwd, str) or len(pwd) < 8:
            raise AppError(
                "VALIDATION_ERROR",
                "'password' must be at least 8 characters long.",
                400,
                {"field": "password"},
            )
        updates["password"] = pwd
    if not updates:
        raise AppError("VALIDATION_ERROR", "No valid fields provided for update.", 400)
    return updates


def validate_status_transition(payload: Any) -> dict[str, str]:
    data = _require_dict(payload)
    raw_status = data.get("status") if "status" in data else data.get("to_status")
    status = _clean_str(raw_status, "status", required=True, max_len=32).lower()
    valid_statuses = {s.value for s in JobCardStatus}
    if status not in valid_statuses:
        raise AppError(
            "VALIDATION_ERROR",
            f"'status' must be one of: {', '.join(sorted(valid_statuses))}.",
            400,
            {"field": "status"},
        )
    remarks = _clean_str(data.get("remarks"), "remarks", max_len=1000)
    return {"status": status, "remarks": remarks}


def validate_service_note_create(payload: Any) -> dict[str, Any]:
    data = _require_dict(payload)
    raw_text = data.get("note_text") if "note_text" in data else data.get("note")
    return {
        "note_text": _clean_str(raw_text, "note_text", required=True, max_len=2000),
        "is_customer_visible": _parse_bool(
            data.get("is_customer_visible"),
            "is_customer_visible",
            default=False,
        ),
    }


# ---------------------------------------------------------------------------
# Serializers (never expose password_hash)
# ---------------------------------------------------------------------------

def serialize_role(role) -> dict[str, Any]:
    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
    }


def serialize_branch(branch) -> dict[str, Any]:
    return {
        "id": branch.id,
        "code": branch.code,
        "name": branch.name,
        "city": branch.city,
        "address": branch.address,
        "phone": branch.phone,
        "is_active": branch.is_active,
    }


def serialize_user(user) -> dict[str, Any]:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role_name,
        "role_id": user.role_id,
        "branch_id": user.branch_id,
        "branch_name": user.branch.name if user.branch else None,
        "is_active": user.is_active,
        "created_at": _iso(user.created_at),
        "updated_at": _iso(user.updated_at),
    }


def serialize_status_log(log) -> dict[str, Any]:
    return {
        "id": log.id,
        "job_card_id": log.job_card_id,
        "from_status": log.from_status,
        "to_status": log.to_status,
        "remarks": log.remarks,
        "changed_by_id": log.changed_by_id,
        "changed_by": log.changed_by.full_name if log.changed_by else None,
        "changed_at": _iso(log.changed_at),
    }


def serialize_service_note(note) -> dict[str, Any]:
    return {
        "id": note.id,
        "job_card_id": note.job_card_id,
        "author_id": note.author_id,
        "author": note.author.full_name if note.author else None,
        "note_text": note.note_text,
        "is_customer_visible": note.is_customer_visible,
        "created_at": _iso(note.created_at),
    }


def serialize_tracking_card(job_card) -> dict[str, Any]:
    return {
        "id": job_card.id,
        "job_number": job_card.job_number,
        "branch_id": job_card.branch_id,
        "status": job_card.status,
        "priority": job_card.priority,
        "bay_number": job_card.bay_number,
        "complaint_summary": job_card.complaint_summary,
        "assigned_mechanic_id": job_card.assigned_mechanic_id,
        "assigned_mechanic_name": (
            job_card.assigned_mechanic.full_name if job_card.assigned_mechanic else None
        ),
        "customer_name": job_card.customer.full_name if job_card.customer else None,
        "vehicle_registration_no": (
            job_card.vehicle.registration_no if job_card.vehicle else None
        ),
        "estimated_completion": _iso(job_card.estimated_completion),
        "updated_at": _iso(job_card.updated_at),
    }
