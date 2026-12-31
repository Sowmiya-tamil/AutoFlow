"""REST API routes for Module 1 (Operations: Customers, Vehicles, Job Cards & Items).

All endpoints live under /api/v1 and follow the centralized JSON envelope,
error handling, CSRF protection, and RBAC decorators from Module 2.
"""

from flask import request
from flask_login import current_user

from app.constants import RoleName
from app.errors import AppError
from app.modules.operations import operations_bp, schemas, services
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


def _optional_bool_query(name: str) -> bool:
    return request.args.get(name, "false").strip().lower() in {"1", "true", "yes"}


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------

@operations_bp.get("/customers")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR, RoleName.CASHIER)
def list_customers():
    page, per_page = get_pagination_params()
    include_deleted = _optional_bool_query("include_deleted") and current_user.has_role(
        RoleName.ADMIN, RoleName.BRANCH_MANAGER
    )
    pagination = services.list_customers(
        current_user,
        search=request.args.get("q"),
        branch_id=_optional_int_query("branch_id"),
        include_deleted=include_deleted,
        page=page,
        per_page=per_page,
    )
    return success_response(
        data=[schemas.serialize_customer(c) for c in pagination.items],
        meta=pagination_meta(pagination),
    )


@operations_bp.post("/customers")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def create_customer():
    data = schemas.validate_customer_create(
        request.get_json(silent=True),
        default_branch_id=current_user.branch_id,
    )
    customer = services.create_customer(current_user, data)
    return success_response(
        data=schemas.serialize_customer(customer),
        message="Customer registered successfully.",
        status_code=201,
    )


@operations_bp.get("/customers/<int:customer_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR, RoleName.CASHIER)
def get_customer(customer_id: int):
    customer = services.get_customer_or_404(current_user, customer_id)
    return success_response(data=schemas.serialize_customer(customer, include_vehicles=True))


@operations_bp.put("/customers/<int:customer_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def update_customer(customer_id: int):
    updates = schemas.validate_customer_update(request.get_json(silent=True))
    customer = services.update_customer(current_user, customer_id, updates)
    return success_response(
        data=schemas.serialize_customer(customer),
        message="Customer updated successfully.",
    )


@operations_bp.delete("/customers/<int:customer_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def delete_customer(customer_id: int):
    customer = services.soft_delete_customer(current_user, customer_id)
    return success_response(
        data=schemas.serialize_customer(customer),
        message="Customer soft-deleted successfully.",
    )


# ---------------------------------------------------------------------------
# Vehicles
# ---------------------------------------------------------------------------

@operations_bp.get("/vehicles")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def list_vehicles():
    page, per_page = get_pagination_params()
    include_deleted = _optional_bool_query("include_deleted") and current_user.has_role(
        RoleName.ADMIN, RoleName.BRANCH_MANAGER
    )
    pagination = services.list_vehicles(
        current_user,
        search=request.args.get("q"),
        customer_id=_optional_int_query("customer_id"),
        branch_id=_optional_int_query("branch_id"),
        include_deleted=include_deleted,
        page=page,
        per_page=per_page,
    )
    return success_response(
        data=[schemas.serialize_vehicle(v, include_customer=True) for v in pagination.items],
        meta=pagination_meta(pagination),
    )


@operations_bp.post("/vehicles")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def create_vehicle():
    data = schemas.validate_vehicle_create(request.get_json(silent=True))
    vehicle = services.create_vehicle(current_user, data)
    return success_response(
        data=schemas.serialize_vehicle(vehicle, include_customer=True),
        message="Vehicle registered successfully.",
        status_code=201,
    )


@operations_bp.get("/vehicles/<int:vehicle_id>")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def get_vehicle(vehicle_id: int):
    vehicle = services.get_vehicle_or_404(current_user, vehicle_id)
    return success_response(data=schemas.serialize_vehicle(vehicle, include_customer=True))


@operations_bp.put("/vehicles/<int:vehicle_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def update_vehicle(vehicle_id: int):
    updates = schemas.validate_vehicle_update(request.get_json(silent=True))
    vehicle = services.update_vehicle(current_user, vehicle_id, updates)
    return success_response(
        data=schemas.serialize_vehicle(vehicle, include_customer=True),
        message="Vehicle updated successfully.",
    )


@operations_bp.delete("/vehicles/<int:vehicle_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def delete_vehicle(vehicle_id: int):
    vehicle = services.soft_delete_vehicle(current_user, vehicle_id)
    return success_response(
        data=schemas.serialize_vehicle(vehicle),
        message="Vehicle soft-deleted successfully.",
    )


# ---------------------------------------------------------------------------
# Job Cards
# ---------------------------------------------------------------------------

@operations_bp.get("/job-cards")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def list_job_cards():
    page, per_page = get_pagination_params()
    pagination = services.list_job_cards(
        current_user,
        search=request.args.get("q"),
        branch_id=_optional_int_query("branch_id"),
        status=request.args.get("status"),
        priority=request.args.get("priority"),
        mechanic_id=_optional_int_query("mechanic_id"),
        customer_id=_optional_int_query("customer_id"),
        vehicle_id=_optional_int_query("vehicle_id"),
        sort=request.args.get("sort", "newest"),
        page=page,
        per_page=per_page,
    )
    return success_response(
        data=[schemas.serialize_job_card(jc, include_items=False) for jc in pagination.items],
        meta=pagination_meta(pagination),
    )


@operations_bp.post("/job-cards")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def create_job_card():
    data = schemas.validate_job_card_create(
        request.get_json(silent=True),
        default_branch_id=current_user.branch_id,
    )
    job_card = services.create_job_card(current_user, data)
    return success_response(
        data=schemas.serialize_job_card(job_card, include_items=True),
        message="Job card created successfully.",
        status_code=201,
    )


@operations_bp.get("/job-cards/<int:job_card_id>")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def get_job_card(job_card_id: int):
    job_card = services.get_job_card_for_user(current_user, job_card_id)
    return success_response(data=schemas.serialize_job_card(job_card, include_items=True))


@operations_bp.put("/job-cards/<int:job_card_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def update_job_card(job_card_id: int):
    updates = schemas.validate_job_card_update(request.get_json(silent=True))
    job_card = services.update_job_card(current_user, job_card_id, updates)
    return success_response(
        data=schemas.serialize_job_card(job_card, include_items=True),
        message="Job card updated successfully.",
    )


@operations_bp.delete("/job-cards/<int:job_card_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def delete_job_card(job_card_id: int):
    deleted = services.delete_job_card(current_user, job_card_id)
    return success_response(
        data=deleted,
        message=f"Job card '{deleted['job_number']}' deleted successfully.",
    )


# ---------------------------------------------------------------------------
# Job Card Items
# ---------------------------------------------------------------------------

@operations_bp.post("/job-cards/<int:job_card_id>/items")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR, RoleName.MECHANIC)
def add_job_card_item(job_card_id: int):
    data = schemas.validate_job_card_item_create(request.get_json(silent=True))
    item = services.add_job_card_item(current_user, job_card_id, data)
    return success_response(
        data=schemas.serialize_job_card_item(item),
        message="Job card item added successfully.",
        status_code=201,
    )


@operations_bp.put("/job-cards/<int:job_card_id>/items/<int:item_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR, RoleName.MECHANIC)
def update_job_card_item(job_card_id: int, item_id: int):
    updates = schemas.validate_job_card_item_update(request.get_json(silent=True))
    item = services.update_job_card_item(current_user, job_card_id, item_id, updates)
    return success_response(
        data=schemas.serialize_job_card_item(item),
        message="Job card item updated successfully.",
    )


@operations_bp.delete("/job-cards/<int:job_card_id>/items/<int:item_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def delete_job_card_item(job_card_id: int, item_id: int):
    services.delete_job_card_item(current_user, job_card_id, item_id)
    return success_response(message="Job card item removed successfully.")
