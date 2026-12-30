"""Authentication, User, Role, and Branch REST API routes (Module 2)."""

from flask import request
from flask_login import current_user, login_user, logout_user

from app.constants import RoleName
from app.errors import AppError
from app.modules.tracking import auth_bp, schemas, services
from app.modules.tracking.decorators import role_required
from app.responses import get_pagination_params, pagination_meta, success_response


def _require_auth():
    if not current_user.is_authenticated:
        raise AppError("UNAUTHORIZED", "Authentication is required.", 401)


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


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------

@auth_bp.post("/auth/login")
def login():
    creds = schemas.validate_login(request.get_json(silent=True))
    user = services.authenticate_user(creds["email"], creds["password"])
    login_user(user)
    return success_response(
        data=schemas.serialize_user(user),
        message="Signed in successfully.",
    )


@auth_bp.post("/auth/logout")
def logout():
    _require_auth()
    logout_user()
    return success_response(message="Signed out successfully.")


@auth_bp.get("/auth/me")
def me():
    _require_auth()
    return success_response(data=schemas.serialize_user(current_user))


# ---------------------------------------------------------------------------
# Roles, Branches, and Users
# ---------------------------------------------------------------------------

@auth_bp.get("/roles")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def list_roles():
    roles = services.list_roles()
    return success_response(data=[schemas.serialize_role(r) for r in roles])


@auth_bp.get("/branches")
def list_branches():
    _require_auth()
    branches = services.list_branches_for_user(current_user)
    return success_response(data=[schemas.serialize_branch(b) for b in branches])


@auth_bp.get("/users")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def list_users():
    page, per_page = get_pagination_params()
    pagination = services.list_users(
        current_user,
        branch_id=_optional_int_query("branch_id"),
        role=request.args.get("role"),
        page=page,
        per_page=per_page,
    )
    return success_response(
        data=[schemas.serialize_user(u) for u in pagination.items],
        meta=pagination_meta(pagination),
    )


@auth_bp.post("/users")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def create_user():
    data = schemas.validate_user_create(request.get_json(silent=True))
    user = services.create_user(current_user, data)
    return success_response(
        data=schemas.serialize_user(user),
        message="User created successfully.",
        status_code=201,
    )


@auth_bp.put("/users/<int:user_id>")
@role_required(RoleName.ADMIN, RoleName.BRANCH_MANAGER)
def update_user(user_id: int):
    updates = schemas.validate_user_update(request.get_json(silent=True))
    user = services.update_user(current_user, user_id, updates)
    return success_response(
        data=schemas.serialize_user(user),
        message="User updated successfully.",
    )
