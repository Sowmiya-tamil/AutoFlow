"""Authentication, RBAC user management, and real-time service tracking logic (Module 2)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.constants import (
    ALLOWED_STATUS_TRANSITIONS,
    JobCardStatus,
    PRIMARY_WORKFLOW_STAGES,
    RoleName,
)
from app.errors import AppError
from app.extensions import db
from app.models.auth import Role, User
from app.models.branch import Branch
from app.models.operations import JobCard
from app.models.tracking import ServiceNote, ServiceStatusLog
from app.modules.operations.services import get_job_card_or_404
from app.modules.tracking import events, schemas


def _assert_branch_access(user: User, branch_id: int) -> None:
    if not user.can_access_branch(branch_id):
        raise AppError("FORBIDDEN", "Access to this branch is denied.", 403)


def _assert_can_mutate_job(user: User, job_card: JobCard) -> None:
    """Enforce branch isolation, role restrictions, and mechanic assignment checks."""
    _assert_branch_access(user, job_card.branch_id)
    if user.has_role(RoleName.CASHIER):
        raise AppError("FORBIDDEN", "Cashiers cannot update service status or notes.", 403)
    if user.has_role(RoleName.MECHANIC) and job_card.assigned_mechanic_id != user.id:
        raise AppError(
            "FORBIDDEN",
            "Mechanics can only update job cards assigned to them.",
            403,
        )


# ---------------------------------------------------------------------------
# Authentication & RBAC services
# ---------------------------------------------------------------------------

def authenticate_user(email: str, password: str) -> User:
    user = User.query.filter_by(email=email.strip().lower()).first()
    if not user or not user.check_password(password):
        raise AppError("UNAUTHORIZED", "Invalid email or password.", 401)
    if not user.is_active:
        raise AppError("FORBIDDEN", "This user account has been deactivated.", 403)
    return user


def list_roles() -> list[Role]:
    return Role.query.order_by(Role.id.asc()).all()


def list_branches_for_user(user: User) -> list[Branch]:
    query = Branch.query.filter_by(is_active=True)
    if not user.has_role(RoleName.ADMIN):
        query = query.filter_by(id=user.branch_id)
    return query.order_by(Branch.name.asc()).all()


def list_active_mechanics(user: User, *, branch_id: int | None = None) -> list[User]:
    """Return active mechanics scoped to the user's authorized branch."""
    query = (
        User.query.join(Role, User.role_id == Role.id)
        .filter(Role.name == RoleName.MECHANIC.value, User.is_active.is_(True))
    )
    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(User.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(User.branch_id == user.branch_id)
    return query.order_by(User.full_name.asc()).all()


def list_users(
    actor: User,
    *,
    branch_id: int | None = None,
    role: str | None = None,
    page: int = 1,
    per_page: int = 20,
):
    query = User.query
    if actor.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(User.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(actor, branch_id)
        query = query.filter(User.branch_id == actor.branch_id)

    if role:
        query = query.join(Role, User.role_id == Role.id).filter(Role.name == role.strip().lower())

    return query.order_by(User.created_at.desc(), User.id.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False,
    )


def create_user(actor: User, data: dict[str, Any]) -> User:
    target_role = Role.query.filter_by(name=data["role"]).first()
    if not target_role:
        raise AppError("NOT_FOUND", f"Role '{data['role']}' was not found.", 404)

    branch_id = data["branch_id"]
    if not actor.has_role(RoleName.ADMIN):
        # Branch managers can only create non-admin staff inside their own branch
        if data["role"] == RoleName.ADMIN.value:
            raise AppError("FORBIDDEN", "Only admins can create admin accounts.", 403)
        branch_id = actor.branch_id

    if branch_id is not None:
        branch = db.session.get(Branch, branch_id)
        if not branch or not branch.is_active:
            raise AppError("NOT_FOUND", f"Active branch {branch_id} was not found.", 404)
    elif data["role"] != RoleName.ADMIN.value:
        raise AppError("VALIDATION_ERROR", "Non-admin users must be assigned to a branch.", 400)

    if User.query.filter_by(email=data["email"]).first():
        raise AppError("CONFLICT", f"A user with email '{data['email']}' already exists.", 409)

    user = User(
        full_name=data["full_name"],
        email=data["email"],
        role_id=target_role.id,
        branch_id=branch_id,
        is_active=data["is_active"],
    )
    user.set_password(data["password"])
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise AppError("CONFLICT", "User email already exists.", 409) from exc
    return user


def update_user(actor: User, user_id: int, updates: dict[str, Any]) -> User:
    target = db.session.get(User, user_id)
    if not target:
        raise AppError("NOT_FOUND", f"User {user_id} was not found.", 404)

    if not actor.has_role(RoleName.ADMIN):
        if target.branch_id != actor.branch_id:
            raise AppError("FORBIDDEN", "Cannot modify users from another branch.", 403)
        if target.has_role(RoleName.ADMIN) or updates.get("role") == RoleName.ADMIN.value:
            raise AppError("FORBIDDEN", "Only admins can assign or modify admin accounts.", 403)
        if "branch_id" in updates and updates["branch_id"] != actor.branch_id:
            raise AppError("FORBIDDEN", "Branch managers cannot move users to another branch.", 403)

    if "role" in updates:
        role = Role.query.filter_by(name=updates["role"]).first()
        if not role:
            raise AppError("NOT_FOUND", f"Role '{updates['role']}' was not found.", 404)
        target.role_id = role.id

    if "branch_id" in updates:
        branch_id = updates["branch_id"]
        if branch_id is not None:
            branch = db.session.get(Branch, branch_id)
            if not branch or not branch.is_active:
                raise AppError("NOT_FOUND", f"Active branch {branch_id} was not found.", 404)
        target.branch_id = branch_id

    if "full_name" in updates:
        target.full_name = updates["full_name"]
    if "is_active" in updates:
        target.is_active = updates["is_active"]
    if "password" in updates:
        target.set_password(updates["password"])

    db.session.commit()
    return target


# ---------------------------------------------------------------------------
# Service status tracking & timeline services
# ---------------------------------------------------------------------------

def get_tracking_board(user: User, *, branch_id: int | None = None) -> dict[str, Any]:
    query = JobCard.query
    if user.has_role(RoleName.ADMIN):
        if branch_id is not None:
            query = query.filter(JobCard.branch_id == branch_id)
    else:
        if branch_id is not None:
            _assert_branch_access(user, branch_id)
        query = query.filter(JobCard.branch_id == user.branch_id)

    cards = query.order_by(JobCard.updated_at.desc(), JobCard.id.desc()).all()
    grouped: dict[str, list[dict[str, Any]]] = {status.value: [] for status in JobCardStatus}
    for card in cards:
        grouped.setdefault(card.status, []).append(schemas.serialize_tracking_card(card))

    return {
        "primary_stages": [s.value for s in PRIMARY_WORKFLOW_STAGES],
        "columns": grouped,
        "total_cards": len(cards),
    }


def transition_job_card_status(
    user: User,
    job_card_id: int,
    to_status: str,
    remarks: str = "",
) -> tuple[JobCard, ServiceStatusLog]:
    job_card = get_job_card_or_404(job_card_id)
    _assert_can_mutate_job(user, job_card)

    from_status = job_card.status
    allowed = {s.value for s in ALLOWED_STATUS_TRANSITIONS.get(from_status, set())}
    if to_status not in allowed:
        raise AppError(
            "INVALID_TRANSITION",
            f"Cannot transition job card from '{from_status}' to '{to_status}'.",
            422,
            {"from_status": from_status, "allowed_next": sorted(allowed)},
        )

    now = datetime.now(timezone.utc)
    job_card.status = to_status
    if to_status == JobCardStatus.READY_FOR_DELIVERY.value and job_card.completed_at is None:
        job_card.completed_at = now
    elif to_status == JobCardStatus.DELIVERED.value:
        if job_card.completed_at is None:
            job_card.completed_at = now
        job_card.delivered_at = now

    log = ServiceStatusLog(
        job_card_id=job_card.id,
        changed_by_id=user.id,
        from_status=from_status,
        to_status=to_status,
        remarks=remarks,
        changed_at=now,
    )
    db.session.add(log)
    db.session.commit()

    # Single canonical real-time event broadcast per status transition
    events.emit_job_card_status_changed(
        job_card_id=job_card.id,
        job_number=job_card.job_number,
        branch_id=job_card.branch_id,
        from_status=from_status,
        to_status=to_status,
        changed_by=user.full_name,
        remarks=remarks,
    )
    return job_card, log


def get_job_card_status_history(user: User, job_card_id: int) -> list[ServiceStatusLog]:
    job_card = get_job_card_or_404(job_card_id)
    _assert_branch_access(user, job_card.branch_id)
    return (
        ServiceStatusLog.query.filter_by(job_card_id=job_card.id)
        .order_by(ServiceStatusLog.changed_at.asc(), ServiceStatusLog.id.asc())
        .all()
    )


def list_job_card_notes(user: User, job_card_id: int) -> list[ServiceNote]:
    job_card = get_job_card_or_404(job_card_id)
    _assert_branch_access(user, job_card.branch_id)
    return (
        ServiceNote.query.filter_by(job_card_id=job_card.id)
        .order_by(ServiceNote.created_at.asc(), ServiceNote.id.asc())
        .all()
    )


def add_service_note(
    user: User,
    job_card_id: int,
    note_text: str,
    is_customer_visible: bool = False,
) -> ServiceNote:
    job_card = get_job_card_or_404(job_card_id)
    _assert_can_mutate_job(user, job_card)

    note = ServiceNote(
        job_card_id=job_card.id,
        author_id=user.id,
        note_text=note_text,
        is_customer_visible=is_customer_visible,
    )
    db.session.add(note)
    db.session.commit()

    note_data = schemas.serialize_service_note(note)
    events.emit_job_card_note_added(
        job_card_id=job_card.id,
        branch_id=job_card.branch_id,
        note_data=note_data,
    )
    return note


def get_job_card_timeline(user: User, job_card_id: int) -> dict[str, Any]:
    job_card = get_job_card_or_404(job_card_id)
    _assert_branch_access(user, job_card.branch_id)

    status_logs = [
        schemas.serialize_status_log(log)
        for log in ServiceStatusLog.query.filter_by(job_card_id=job_card.id)
        .order_by(ServiceStatusLog.changed_at.asc(), ServiceStatusLog.id.asc())
        .all()
    ]
    notes = [
        schemas.serialize_service_note(note)
        for note in ServiceNote.query.filter_by(job_card_id=job_card.id)
        .order_by(ServiceNote.created_at.asc(), ServiceNote.id.asc())
        .all()
    ]

    entries: list[dict[str, Any]] = []
    for log in status_logs:
        entries.append({"type": "status_change", "timestamp": log["changed_at"], "data": log})
    for note in notes:
        entries.append({"type": "note", "timestamp": note["created_at"], "data": note})
    entries.sort(key=lambda item: item["timestamp"] or "")

    return {
        "job_card_id": job_card.id,
        "job_number": job_card.job_number,
        "current_status": job_card.status,
        "status_logs": status_logs,
        "notes": notes,
        "timeline": entries,
    }
