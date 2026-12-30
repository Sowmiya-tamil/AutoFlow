"""Socket.IO event handlers and centralized event emitters (Module 2).

Rooms supported:
- branch:<branch_id>
- job:<job_card_id>
- all_branches (admin only)
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from flask_login import current_user
from flask_socketio import SocketIO, emit, join_room, leave_room

from app.constants import RoleName
from app.extensions import db
from app.models.operations import JobCard
from app.sockets import branch_room, emit_branch_event, emit_job_event, job_room


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Socket.IO connection & room authorization handlers
# ---------------------------------------------------------------------------

def register_events(socketio: SocketIO) -> None:
    @socketio.on("connect")
    def handle_connect():
        if not current_user.is_authenticated:
            return False  # Reject unauthenticated WebSocket connections
        if current_user.has_role(RoleName.ADMIN):
            join_room("all_branches")
        elif current_user.branch_id is not None:
            join_room(branch_room(current_user.branch_id))
        emit(
            "connected",
            {
                "user_id": current_user.id,
                "role": current_user.role_name,
                "branch_id": current_user.branch_id,
            },
        )

    @socketio.on("join_all_branches")
    def handle_join_all_branches():
        if not current_user.is_authenticated:
            emit("error", {"code": "UNAUTHORIZED", "message": "Authentication required."})
            return
        if not current_user.has_role(RoleName.ADMIN):
            emit("error", {"code": "FORBIDDEN", "message": "Only admins can join all_branches."})
            return
        join_room("all_branches")
        emit("room_joined", {"room": "all_branches"})

    @socketio.on("join_branch")
    def handle_join_branch(data):
        if not current_user.is_authenticated:
            emit("error", {"code": "UNAUTHORIZED", "message": "Authentication required."})
            return
        try:
            branch_id = int((data or {}).get("branch_id"))
        except (TypeError, ValueError):
            emit("error", {"code": "VALIDATION_ERROR", "message": "Valid branch_id is required."})
            return
        if not current_user.can_access_branch(branch_id):
            emit("error", {"code": "FORBIDDEN", "message": "Branch room access denied."})
            return
        join_room(branch_room(branch_id))
        emit("room_joined", {"room": branch_room(branch_id)})

    @socketio.on("leave_branch")
    def handle_leave_branch(data):
        if not current_user.is_authenticated:
            return
        try:
            branch_id = int((data or {}).get("branch_id"))
        except (TypeError, ValueError):
            return
        leave_room(branch_room(branch_id))

    @socketio.on("join_job")
    def handle_join_job(data):
        if not current_user.is_authenticated:
            emit("error", {"code": "UNAUTHORIZED", "message": "Authentication required."})
            return
        try:
            job_card_id = int((data or {}).get("job_card_id"))
        except (TypeError, ValueError):
            emit("error", {"code": "VALIDATION_ERROR", "message": "Valid job_card_id is required."})
            return
        job_card = db.session.get(JobCard, job_card_id)
        if not job_card:
            emit("error", {"code": "NOT_FOUND", "message": "Job card not found."})
            return
        if not current_user.can_access_branch(job_card.branch_id):
            emit("error", {"code": "FORBIDDEN", "message": "Job room access denied."})
            return
        join_room(job_room(job_card_id))
        emit("room_joined", {"room": job_room(job_card_id)})

    @socketio.on("leave_job")
    def handle_leave_job(data):
        if not current_user.is_authenticated:
            return
        try:
            job_card_id = int((data or {}).get("job_card_id"))
        except (TypeError, ValueError):
            return
        leave_room(job_room(job_card_id))


# ---------------------------------------------------------------------------
# Canonical real-time event emitters (single emit per operation)
# ---------------------------------------------------------------------------

def emit_job_card_created(job_card_data: dict[str, Any], branch_id: int) -> None:
    emit_branch_event(
        "job_card.created",
        branch_id,
        {
            "job_card_id": job_card_data.get("id"),
            "job_number": job_card_data.get("job_number"),
            "branch_id": branch_id,
            "job_card": job_card_data,
            "timestamp": _now_iso(),
        },
    )


def emit_job_card_updated(
    job_card_id: int,
    branch_id: int,
    changes: dict[str, Any],
) -> None:
    emit_job_event(
        "job_card.updated",
        branch_id,
        job_card_id,
        {
            "job_card_id": job_card_id,
            "branch_id": branch_id,
            "changes": changes,
            "timestamp": _now_iso(),
        },
    )


def emit_job_card_status_changed(
    *,
    job_card_id: int,
    job_number: str,
    branch_id: int,
    from_status: str,
    to_status: str,
    changed_by: str,
    remarks: str = "",
) -> None:
    emit_job_event(
        "job_card.status_changed",
        branch_id,
        job_card_id,
        {
            "job_card_id": job_card_id,
            "job_number": job_number,
            "branch_id": branch_id,
            "from_status": from_status,
            "to_status": to_status,
            "changed_by": changed_by,
            "remarks": remarks,
            "timestamp": _now_iso(),
        },
    )


def emit_job_card_note_added(
    *,
    job_card_id: int,
    branch_id: int,
    note_data: dict[str, Any],
) -> None:
    emit_job_event(
        "job_card.note_added",
        branch_id,
        job_card_id,
        {
            "job_card_id": job_card_id,
            "branch_id": branch_id,
            "note": note_data,
            "timestamp": _now_iso(),
        },
    )


def emit_invoice_generated(
    *,
    invoice_id: int,
    invoice_number: str,
    job_card_id: int,
    branch_id: int,
    total_amount: float,
) -> None:
    emit_job_event(
        "invoice.generated",
        branch_id,
        job_card_id,
        {
            "invoice_id": invoice_id,
            "invoice_number": invoice_number,
            "job_card_id": job_card_id,
            "branch_id": branch_id,
            "total_amount": total_amount,
            "timestamp": _now_iso(),
        },
    )


def emit_payment_recorded(
    *,
    payment_id: int,
    invoice_id: int,
    job_card_id: int,
    branch_id: int,
    amount: float,
    invoice_status: str,
) -> None:
    emit_job_event(
        "payment.recorded",
        branch_id,
        job_card_id,
        {
            "payment_id": payment_id,
            "invoice_id": invoice_id,
            "job_card_id": job_card_id,
            "branch_id": branch_id,
            "amount": amount,
            "invoice_status": invoice_status,
            "timestamp": _now_iso(),
        },
    )
