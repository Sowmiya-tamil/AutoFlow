"""Centralized API error types and Flask error handlers."""

from typing import Any

from flask import Flask, render_template, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from app.responses import error_response


class AppError(Exception):
    """Base application exception mapped to the standard JSON error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


def _wants_json() -> bool:
    if request.path.startswith("/api/"):
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best == "application/json" and (
        request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]
    )


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        return error_response(err.code, err.message, err.status_code, err.details)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(err: CSRFError):
        if _wants_json():
            return error_response("CSRF_ERROR", err.description or "Invalid CSRF token.", 400)
        return render_template("errors/403.html", error=err), 400

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        status = err.code or 500
        if _wants_json():
            code_map = {
                400: "BAD_REQUEST",
                401: "UNAUTHORIZED",
                403: "FORBIDDEN",
                404: "NOT_FOUND",
                405: "METHOD_NOT_ALLOWED",
                409: "CONFLICT",
                422: "UNPROCESSABLE_ENTITY",
            }
            return error_response(
                code_map.get(status, "HTTP_ERROR"),
                err.description or err.name,
                status,
            )
        template_name = f"errors/{status}.html"
        if status in (403, 404, 500):
            return render_template(template_name, error=err), status
        return render_template("errors/500.html", error=err), status

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled exception: %s", err)
        if _wants_json():
            return error_response(
                "INTERNAL_ERROR",
                "An unexpected internal server error occurred.",
                500,
            )
        return render_template("errors/500.html", error=err), 500
