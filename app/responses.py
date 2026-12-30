"""Standardized JSON response envelope and pagination helpers."""

from typing import Any

from flask import current_app, jsonify, request


def success_response(
    data: Any = None,
    message: str | None = None,
    status_code: int = 200,
    meta: dict[str, Any] | None = None,
):
    payload: dict[str, Any] = {"success": True}
    if message is not None:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def error_response(
    code: str,
    message: str,
    status_code: int = 400,
    details: dict[str, Any] | None = None,
):
    error_body: dict[str, Any] = {"code": code, "message": message}
    if details:
        error_body["details"] = details
    return jsonify({"success": False, "error": error_body}), status_code


def get_pagination_params() -> tuple[int, int]:
    default_size = current_app.config.get("DEFAULT_PAGE_SIZE", 20)
    max_size = current_app.config.get("MAX_PAGE_SIZE", 100)
    try:
        page = max(int(request.args.get("page", 1)), 1)
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(request.args.get("per_page", default_size))
        per_page = max(1, min(per_page, max_size))
    except (TypeError, ValueError):
        per_page = default_size
    return page, per_page


def pagination_meta(pagination) -> dict[str, int]:
    return {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
    }
