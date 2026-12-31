"""Business logic and public cross-module service interface for Module 1 (Operations).

Important boundaries:
- Uses the single shared `db` from `app.extensions`.
- Does NOT implement service-status transitions or Socket.IO event emitters
  (those belong to Module 2: Tracking).
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from app.constants import InvoiceStatus, JobCardStatus, RoleName
from app.errors import AppError
from app.extensions import db
from app.models.auth import User
from app.models.branch import Branch
from app.models.operations import Customer, JobCard, JobCardItem, Vehicle
from app.models.tracking import ServiceNote, ServiceStatusLog

TWO_DP = Decimal("0.01")
LOCKED_INVOICE_STATUSES = {InvoiceStatus.PAID.value, InvoiceStatus.VOID.value}
TERMINAL_JOB_STATUSES = {JobCardStatus.DELIVERED.value, JobCardStatus.CANCELLED.value}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _assert_branch_access(user: User, branch_id: int) -> None:
    if not user.can_access_branch(branch_id):
        raise AppError("FORBIDDEN", "You do not have access to this branch.", 403)


def _get_active_branch_or_404(branch_id: int) -> Branch:
    branch = db.session.get(Branch, branch_id)
    if not branch or not branch.is_active:
        raise AppError("NOT_FOUND", f"Active branch {branch_id} was not found.", 404)
    return branch


def _validate_mechanic(mechanic_id: int | None, branch_id: int) -> User | None:
    if mechanic_id is None:
        return None
    mechanic = db.session.get(User, mechanic_id)
    if not mechanic or not mechanic.is_active:
        raise AppError("NOT_FOUND", f"Active mechanic {mechanic_id} was not found.", 404)
    if not mechanic.has_role(RoleName.MECHANIC):
        raise AppError(
            "VALIDATION_ERROR",
            f"User {mechanic_id} does not have the 'mechanic' role.",
            400,
            {"field": "assigned_mechanic_id"},
        )
    if mechanic.branch_id is not None and mechanic.branch_id != branch_id:
        raise AppError(
            "VALIDATION_ERROR",
            "Assigned mechanic does not belong to the selected branch.",
            400,
            {"field": "assigned_mechanic_id"},
        )
    return mechanic


def _compute_line_total(quantity: Decimal, unit_price: Decimal) -> Decimal:
    return (quantity * unit_price).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _generate_job_number() -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"JC-{year}-"
    latest = (
        db.session.query(JobCard.job_number)
        .filter(JobCard.job_number.like(f"{prefix}%"))
        .order_by(JobCard.id.desc())
        .first()
    )
    next_seq = 1
    if latest and latest[0]:
        suffix = latest[0].removeprefix(prefix)
        if suffix.isdigit():
            next_seq = int(suffix) + 1
    return f"{prefix}{next_seq:04d}"


def _commit_or_conflict(message: str) -> None:
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError("CONFLICT", message, 409) from exc


# ---------------------------------------------------------------------------
# Public cross-module service contracts (used by Modules 2 and 4)
# ---------------------------------------------------------------------------

def get_job_card_or_404(job_card_id: int) -> JobCard:
    """Fetch a JobCard by ID or raise AppError('NOT_FOUND', ..., 404)."""
    job_card = db.session.get(JobCard, job_card_id)
    if not job_card:
        raise AppError("NOT_FOUND", f"Job card {job_card_id} was not found.", 404)
    return job_card


def get_billable_job_card(job_card_id: int) -> JobCard:
    """Fetch a JobCard with its line items for invoice generation by Module 4."""
    job_card = get_job_card_or_404(job_card_id)
    # Trigger selectin/relationship load safely inside the session
    _ = list(job_card.items)
    return job_card


# ---------------------------------------------------------------------------
# Customer services
# ---------------------------------------------------------------------------

def list_customers(
    user: User,
    *,
    search: str | None = None,
    branch_id: int | None = None,
    include_deleted: bool = False,
    page: int = 1,
    per_page: int = 20,
):
    query = Customer.query
    if not include_deleted:
        query = query.filter(Customer.is_deleted.is_(False))

    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(Customer.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(Customer.branch_id == user.branch_id)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
                Customer.email.ilike(pattern),
            )
        )

    return query.order_by(Customer.created_at.desc(), Customer.id.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )


def get_customer_or_404(user: User, customer_id: int, *, include_deleted: bool = False) -> Customer:
    query = Customer.query.filter(Customer.id == customer_id)
    if not include_deleted:
        query = query.filter(Customer.is_deleted.is_(False))
    customer = query.first()
    if not customer:
        raise AppError("NOT_FOUND", f"Customer {customer_id} was not found.", 404)
    _assert_branch_access(user, customer.branch_id)
    return customer


def create_customer(user: User, data: dict[str, Any]) -> Customer:
    _assert_branch_access(user, data["branch_id"])
    _get_active_branch_or_404(data["branch_id"])

    existing = Customer.query.filter_by(phone=data["phone"]).first()
    if existing:
        raise AppError(
            "CONFLICT",
            f"A customer with phone '{data['phone']}' already exists.",
            409,
            {"field": "phone"},
        )

    customer = Customer(
        branch_id=data["branch_id"],
        full_name=data["full_name"],
        phone=data["phone"],
        email=data["email"],
        address=data["address"],
    )
    db.session.add(customer)
    _commit_or_conflict("Customer phone number already exists.")
    return customer


def update_customer(user: User, customer_id: int, updates: dict[str, Any]) -> Customer:
    customer = get_customer_or_404(user, customer_id)

    if "branch_id" in updates:
        _assert_branch_access(user, updates["branch_id"])
        _get_active_branch_or_404(updates["branch_id"])

    if "phone" in updates and updates["phone"] != customer.phone:
        conflict = Customer.query.filter(
            Customer.phone == updates["phone"],
            Customer.id != customer.id,
        ).first()
        if conflict:
            raise AppError(
                "CONFLICT",
                f"A customer with phone '{updates['phone']}' already exists.",
                409,
                {"field": "phone"},
            )

    for key, value in updates.items():
        setattr(customer, key, value)

    _commit_or_conflict("Customer phone number already exists.")
    return customer


def soft_delete_customer(user: User, customer_id: int) -> Customer:
    customer = get_customer_or_404(user, customer_id)
    vehicle_count = Vehicle.query.filter(
        Vehicle.customer_id == customer.id,
        Vehicle.is_deleted.is_(False),
    ).count()
    job_card_count = JobCard.query.filter(
        JobCard.customer_id == customer.id,
    ).count()
    if vehicle_count > 0 or job_card_count > 0:
        reasons = []
        if vehicle_count > 0:
            reasons.append(f"{vehicle_count} associated vehicle{'s' if vehicle_count != 1 else ''}")
        if job_card_count > 0:
            reasons.append(f"{job_card_count} associated job card{'s' if job_card_count != 1 else ''}")
        raise AppError(
            "CONFLICT",
            f"Cannot delete customer '{customer.full_name}' because they have {' and '.join(reasons)}.",
            409,
            {"vehicles": vehicle_count, "job_cards": job_card_count},
        )
    try:
        customer.soft_delete()
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError(
            "CONFLICT",
            "Cannot delete customer because related records exist.",
            409,
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return customer


# ---------------------------------------------------------------------------
# Vehicle services
# ---------------------------------------------------------------------------

def list_vehicles(
    user: User,
    *,
    search: str | None = None,
    customer_id: int | None = None,
    branch_id: int | None = None,
    include_deleted: bool = False,
    page: int = 1,
    per_page: int = 20,
):
    query = Vehicle.query.join(Customer, Vehicle.customer_id == Customer.id)
    if not include_deleted:
        query = query.filter(Vehicle.is_deleted.is_(False), Customer.is_deleted.is_(False))

    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(Customer.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(Customer.branch_id == user.branch_id)

    if customer_id is not None:
        query = query.filter(Vehicle.customer_id == customer_id)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Vehicle.registration_no.ilike(pattern),
                Vehicle.make.ilike(pattern),
                Vehicle.model.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
            )
        )

    return query.order_by(Vehicle.created_at.desc(), Vehicle.id.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )


def get_vehicle_or_404(user: User, vehicle_id: int, *, include_deleted: bool = False) -> Vehicle:
    query = Vehicle.query.join(Customer, Vehicle.customer_id == Customer.id).filter(
        Vehicle.id == vehicle_id
    )
    if not include_deleted:
        query = query.filter(Vehicle.is_deleted.is_(False))
    vehicle = query.first()
    if not vehicle:
        raise AppError("NOT_FOUND", f"Vehicle {vehicle_id} was not found.", 404)
    _assert_branch_access(user, vehicle.customer.branch_id)
    return vehicle


def create_vehicle(user: User, data: dict[str, Any]) -> Vehicle:
    customer = get_customer_or_404(user, data["customer_id"])

    existing_reg = Vehicle.query.filter(
        func.upper(Vehicle.registration_no) == data["registration_no"].upper()
    ).first()
    if existing_reg:
        raise AppError(
            "CONFLICT",
            f"Vehicle registration number '{data['registration_no']}' already exists.",
            409,
            {"field": "registration_no"},
        )

    if data["vin"]:
        existing_vin = Vehicle.query.filter(func.upper(Vehicle.vin) == data["vin"].upper()).first()
        if existing_vin:
            raise AppError(
                "CONFLICT",
                f"Vehicle VIN '{data['vin']}' already exists.",
                409,
                {"field": "vin"},
            )

    vehicle = Vehicle(
        customer_id=customer.id,
        registration_no=data["registration_no"],
        make=data["make"],
        model=data["model"],
        year=data["year"],
        color=data["color"],
        vin=data["vin"],
        fuel_type=data["fuel_type"],
        odometer_km=data["odometer_km"],
    )
    db.session.add(vehicle)
    _commit_or_conflict("Duplicate vehicle registration number or VIN.")
    return vehicle


def update_vehicle(user: User, vehicle_id: int, updates: dict[str, Any]) -> Vehicle:
    vehicle = get_vehicle_or_404(user, vehicle_id)

    if "customer_id" in updates and updates["customer_id"] != vehicle.customer_id:
        get_customer_or_404(user, updates["customer_id"])

    if "registration_no" in updates and updates["registration_no"] != vehicle.registration_no:
        conflict = Vehicle.query.filter(
            func.upper(Vehicle.registration_no) == updates["registration_no"].upper(),
            Vehicle.id != vehicle.id,
        ).first()
        if conflict:
            raise AppError(
                "CONFLICT",
                f"Vehicle registration number '{updates['registration_no']}' already exists.",
                409,
                {"field": "registration_no"},
            )

    if updates.get("vin") and updates["vin"] != vehicle.vin:
        vin_conflict = Vehicle.query.filter(
            func.upper(Vehicle.vin) == updates["vin"].upper(),
            Vehicle.id != vehicle.id,
        ).first()
        if vin_conflict:
            raise AppError(
                "CONFLICT",
                f"Vehicle VIN '{updates['vin']}' already exists.",
                409,
                {"field": "vin"},
            )

    for key, value in updates.items():
        setattr(vehicle, key, value)

    _commit_or_conflict("Duplicate vehicle registration number or VIN.")
    return vehicle


def soft_delete_vehicle(user: User, vehicle_id: int) -> Vehicle:
    vehicle = get_vehicle_or_404(user, vehicle_id)
    job_card_count = JobCard.query.filter(
        JobCard.vehicle_id == vehicle.id,
    ).count()
    if job_card_count > 0:
        raise AppError(
            "CONFLICT",
            f"Cannot delete vehicle '{vehicle.registration_no}' because it is linked to {job_card_count} existing job card{'s' if job_card_count != 1 else ''}.",
            409,
            {"job_cards": job_card_count},
        )
    try:
        vehicle.soft_delete()
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError(
            "CONFLICT",
            "Cannot delete vehicle because related records exist.",
            409,
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return vehicle


# ---------------------------------------------------------------------------
# Job card services
# ---------------------------------------------------------------------------

def list_job_cards(
    user: User,
    *,
    search: str | None = None,
    branch_id: int | None = None,
    status: str | None = None,
    priority: str | None = None,
    mechanic_id: int | None = None,
    customer_id: int | None = None,
    vehicle_id: int | None = None,
    sort: str = "newest",
    page: int = 1,
    per_page: int = 20,
):
    query = (
        JobCard.query.join(Customer, JobCard.customer_id == Customer.id)
        .join(Vehicle, JobCard.vehicle_id == Vehicle.id)
    )

    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(JobCard.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(JobCard.branch_id == user.branch_id)

    if status:
        query = query.filter(JobCard.status == status.strip().lower())
    if priority:
        query = query.filter(JobCard.priority == priority.strip().lower())
    if mechanic_id is not None:
        query = query.filter(JobCard.assigned_mechanic_id == mechanic_id)
    if customer_id is not None:
        query = query.filter(JobCard.customer_id == customer_id)
    if vehicle_id is not None:
        query = query.filter(JobCard.vehicle_id == vehicle_id)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                JobCard.job_number.ilike(pattern),
                JobCard.complaint_summary.ilike(pattern),
                Customer.full_name.ilike(pattern),
                Customer.phone.ilike(pattern),
                Vehicle.registration_no.ilike(pattern),
            )
        )

    sort_map = {
        "newest": (JobCard.created_at.desc(), JobCard.id.desc()),
        "oldest": (JobCard.created_at.asc(), JobCard.id.asc()),
        "eta_asc": (JobCard.estimated_completion.asc(), JobCard.id.asc()),
        "eta_desc": (JobCard.estimated_completion.desc(), JobCard.id.desc()),
    }
    order_clauses = sort_map.get(sort, sort_map["newest"])

    return query.order_by(*order_clauses).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )


def get_job_card_for_user(user: User, job_card_id: int) -> JobCard:
    job_card = get_job_card_or_404(job_card_id)
    _assert_branch_access(user, job_card.branch_id)
    return job_card


def create_job_card(user: User, data: dict[str, Any]) -> JobCard:
    _assert_branch_access(user, data["branch_id"])
    _get_active_branch_or_404(data["branch_id"])

    customer = Customer.query.filter_by(id=data["customer_id"], is_deleted=False).first()
    if not customer:
        raise AppError("NOT_FOUND", f"Customer {data['customer_id']} was not found.", 404)
    _assert_branch_access(user, customer.branch_id)

    vehicle = Vehicle.query.filter_by(id=data["vehicle_id"], is_deleted=False).first()
    if not vehicle:
        raise AppError("NOT_FOUND", f"Vehicle {data['vehicle_id']} was not found.", 404)

    if vehicle.customer_id != customer.id:
        raise AppError(
            "VALIDATION_ERROR",
            "Selected vehicle does not belong to the selected customer.",
            400,
            {"customer_id": customer.id, "vehicle_id": vehicle.id},
        )

    mechanic = _validate_mechanic(data["assigned_mechanic_id"], data["branch_id"])

    job_card = JobCard(
        job_number=_generate_job_number(),
        branch_id=data["branch_id"],
        customer_id=customer.id,
        vehicle_id=vehicle.id,
        assigned_mechanic_id=mechanic.id if mechanic else None,
        created_by_id=user.id,
        status=JobCardStatus.RECEIVED.value,
        priority=data["priority"],
        bay_number=data["bay_number"],
        complaint_summary=data["complaint_summary"],
        estimated_completion=data["estimated_completion"],
    )
    db.session.add(job_card)
    _commit_or_conflict("Could not create job card due to a conflicting job number.")

    # Emit only after successful commit (lazy import avoids circular imports)
    from app.modules.operations import schemas as ops_schemas
    from app.modules.tracking import events as tracking_events

    tracking_events.emit_job_card_created(
        ops_schemas.serialize_job_card(job_card, include_items=False),
        job_card.branch_id,
    )
    return job_card


def update_job_card(user: User, job_card_id: int, updates: dict[str, Any]) -> JobCard:
    job_card = get_job_card_for_user(user, job_card_id)

    if "assigned_mechanic_id" in updates:
        _validate_mechanic(updates["assigned_mechanic_id"], job_card.branch_id)

    for key, value in updates.items():
        setattr(job_card, key, value)

    db.session.commit()

    from app.modules.tracking import events as tracking_events

    safe_changes = {
        k: (v.isoformat() if hasattr(v, "isoformat") else v)
        for k, v in updates.items()
    }
    tracking_events.emit_job_card_updated(job_card.id, job_card.branch_id, safe_changes)
    return job_card


def delete_job_card(user: User, job_card_id: int) -> dict[str, Any]:
    """Delete a job card only when it has no Billing or Tracking records attached."""
    job_card = get_job_card_for_user(user, job_card_id)

    if job_card.invoice is not None:
        raise AppError(
            "CONFLICT",
            f"Cannot delete job card '{job_card.job_number}' because it is linked to invoice '{job_card.invoice.invoice_number}'.",
            409,
            {"invoice_id": job_card.invoice.id, "invoice_number": job_card.invoice.invoice_number},
        )

    status_log_count = ServiceStatusLog.query.filter_by(job_card_id=job_card.id).count()
    note_count = ServiceNote.query.filter_by(job_card_id=job_card.id).count()
    if status_log_count > 0 or note_count > 0:
        reasons = []
        if status_log_count > 0:
            reasons.append(f"{status_log_count} status log{'s' if status_log_count != 1 else ''}")
        if note_count > 0:
            reasons.append(f"{note_count} service note{'s' if note_count != 1 else ''}")
        raise AppError(
            "CONFLICT",
            f"Cannot delete job card '{job_card.job_number}' because it has tracking history ({' and '.join(reasons)}).",
            409,
            {"status_logs": status_log_count, "notes": note_count},
        )

    summary = {"id": job_card.id, "job_number": job_card.job_number}
    try:
        db.session.delete(job_card)
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError(
            "CONFLICT",
            f"Cannot delete job card '{job_card.job_number}' because related records exist.",
            409,
        ) from exc
    except Exception:
        db.session.rollback()
        raise
    return summary


# ---------------------------------------------------------------------------
# Job card item services
# ---------------------------------------------------------------------------

def _assert_items_mutable(job_card: JobCard) -> None:
    if job_card.invoice and job_card.invoice.status in LOCKED_INVOICE_STATUSES:
        raise AppError(
            "CONFLICT",
            f"Cannot modify job card items when invoice is '{job_card.invoice.status}'.",
            409,
        )


def add_job_card_item(user: User, job_card_id: int, data: dict[str, Any]) -> JobCardItem:
    job_card = get_job_card_for_user(user, job_card_id)
    _assert_items_mutable(job_card)

    line_total = _compute_line_total(data["quantity"], data["unit_price"])
    item = JobCardItem(
        job_card_id=job_card.id,
        item_type=data["item_type"],
        description=data["description"],
        quantity=data["quantity"],
        unit_price=data["unit_price"],
        line_total=line_total,
    )
    db.session.add(item)
    db.session.commit()
    return item


def update_job_card_item(
    user: User,
    job_card_id: int,
    item_id: int,
    updates: dict[str, Any],
) -> JobCardItem:
    job_card = get_job_card_for_user(user, job_card_id)
    _assert_items_mutable(job_card)

    item = JobCardItem.query.filter_by(id=item_id, job_card_id=job_card.id).first()
    if not item:
        raise AppError("NOT_FOUND", f"Item {item_id} was not found on job card {job_card_id}.", 404)

    for key, value in updates.items():
        setattr(item, key, value)

    item.line_total = _compute_line_total(Decimal(str(item.quantity)), Decimal(str(item.unit_price)))
    db.session.commit()
    return item


def delete_job_card_item(user: User, job_card_id: int, item_id: int) -> None:
    job_card = get_job_card_for_user(user, job_card_id)
    _assert_items_mutable(job_card)

    item = JobCardItem.query.filter_by(id=item_id, job_card_id=job_card.id).first()
    if not item:
        raise AppError("NOT_FOUND", f"Item {item_id} was not found on job card {job_card_id}.", 404)

    db.session.delete(item)
    db.session.commit()
