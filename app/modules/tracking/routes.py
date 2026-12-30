"""Real-time service tracking, status transition, and timeline REST routes (Module 2)."""

from flask import request
from flask_login import current_user

from app.constants import RoleName
from app.errors import AppError
from app.modules.tracking import schemas, services, tracking_bp
from app.modules.tracking.decorators import role_required
from app.responses import success_response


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


@tracking_bp.get("/tracking/mechanics")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER, RoleName.SERVICE_ADVISOR)
def list_tracking_mechanics():
    mechanics = services.list_active_mechanics(
        current_user,
        branch_id=_optional_int_query("branch_id"),
    )
    return success_response(
        data=[
            {"id": m.id, "full_name": m.full_name, "branch_id": m.branch_id}
            for m in mechanics
        ]
    )


@tracking_bp.get("/tracking/board")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def tracking_board():
    board = services.get_tracking_board(
        current_user,
        branch_id=_optional_int_query("branch_id"),
    )
    return success_response(data=board)


@tracking_bp.route("/tracking/job-cards/<int:job_card_id>/status", methods=["PUT", "PATCH"])
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
)
def update_job_card_status(job_card_id: int):
    data = schemas.validate_status_transition(request.get_json(silent=True))
    job_card, status_log = services.transition_job_card_status(
        current_user,
        job_card_id,
        to_status=data["status"],
        remarks=data["remarks"],
    )
    return success_response(
        data={
            "job_card": schemas.serialize_tracking_card(job_card),
            "status_log": schemas.serialize_status_log(status_log),
        },
        message="Job card status updated successfully.",
    )


@tracking_bp.get("/tracking/job-cards/<int:job_card_id>/status-history")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def status_history(job_card_id: int):
    logs = services.get_job_card_status_history(current_user, job_card_id)
    return success_response(data=[schemas.serialize_status_log(log) for log in logs])


@tracking_bp.get("/tracking/job-cards/<int:job_card_id>/timeline")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def job_card_timeline(job_card_id: int):
    timeline = services.get_job_card_timeline(current_user, job_card_id)
    return success_response(data=timeline)


@tracking_bp.get("/tracking/job-cards/<int:job_card_id>/notes")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
    RoleName.CASHIER,
)
def list_notes(job_card_id: int):
    notes = services.list_job_card_notes(current_user, job_card_id)
    return success_response(data=[schemas.serialize_service_note(n) for n in notes])


@tracking_bp.post("/tracking/job-cards/<int:job_card_id>/notes")
@role_required(
    RoleName.ADMIN,
    RoleName.BRANCH_MANAGER,
    RoleName.SERVICE_ADVISOR,
    RoleName.MECHANIC,
)
def create_note(job_card_id: int):
    data = schemas.validate_service_note_create(request.get_json(silent=True))
    note = services.add_service_note(
        current_user,
        job_card_id,
        note_text=data["note_text"],
        is_customer_visible=data["is_customer_visible"],
    )
    return success_response(
        data=schemas.serialize_service_note(note),
        message="Service note added successfully.",
        status_code=201,
    )
