"""Shared RBAC and branch-scoping decorators provided by Module 2."""

from collections.abc import Callable
from functools import wraps

from flask_login import current_user

from app.constants import RoleName
from app.errors import AppError


def role_required(*roles: str | RoleName) -> Callable:
    """Require an authenticated user possessing one of the specified roles."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                raise AppError("UNAUTHORIZED", "Authentication is required.", 401)
            if not current_user.has_role(*roles):
                raise AppError("FORBIDDEN", "You do not have permission for this action.", 403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def branch_access_required(param_name: str = "branch_id") -> Callable:
    """Ensure the authenticated user can access the requested branch."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                raise AppError("UNAUTHORIZED", "Authentication is required.", 401)
            branch_id = kwargs.get(param_name)
            if branch_id is not None and not current_user.can_access_branch(int(branch_id)):
                raise AppError("FORBIDDEN", "Access to this branch is denied.", 403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator
