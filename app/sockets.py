"""Centralized Flask-SocketIO room helpers and event registration."""

from typing import Any
from uuid import uuid4

from app.extensions import socketio


def branch_room(branch_id: int) -> str:
    return f"branch:{branch_id}"


def job_room(job_card_id: int) -> str:
    return f"job:{job_card_id}"


def _emit_to_unique_rooms(
    event_name: str,
    rooms: list[str],
    payload: dict[str, Any],
    namespace: str = "/",
) -> None:
    """Emit an event once per unique connected client across multiple rooms.

    Prevents duplicate deliveries when an authorized client belongs to more
    than one target room (e.g. both `branch:<id>` and `job:<id>`).
    """
    enriched = dict(payload)
    enriched.setdefault("event_id", uuid4().hex)

    server = getattr(socketio, "server", None)
    manager = getattr(server, "manager", None)
    if manager is not None and hasattr(manager, "get_participants"):
        seen_sids: set[str] = set()
        for room in rooms:
            for sid, _eio_sid in manager.get_participants(namespace, room):
                if sid not in seen_sids:
                    seen_sids.add(sid)
                    socketio.emit(event_name, enriched, to=sid, namespace=namespace)
        return

    # Fallback when no in-memory participant manager is available
    for room in dict.fromkeys(rooms):
        socketio.emit(event_name, enriched, to=room, namespace=namespace)


def emit_branch_event(event_name: str, branch_id: int, payload: dict[str, Any]) -> None:
    """Broadcast an event once per client in the branch room or global admin room."""
    _emit_to_unique_rooms(
        event_name,
        [branch_room(branch_id), "all_branches"],
        payload,
    )


def emit_job_event(
    event_name: str,
    branch_id: int,
    job_card_id: int,
    payload: dict[str, Any],
) -> None:
    """Broadcast a job-specific event once per client across job, branch, and global rooms."""
    _emit_to_unique_rooms(
        event_name,
        [job_room(job_card_id), branch_room(branch_id), "all_branches"],
        payload,
    )


def register_socket_handlers() -> None:
    """Register Socket.IO handlers from Module 2 (tracking.events)."""
    from app.modules.tracking import events as tracking_events

    tracking_events.register_events(socketio)
