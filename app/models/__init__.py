"""Centralized model registry.

Importing this package registers every SQLAlchemy model on the single shared
`db.metadata` so Flask-Migrate / Alembic detects all tables consistently.
"""

from app.models.auth import Role, User
from app.models.billing import Invoice, Payment
from app.models.branch import Branch
from app.models.operations import Customer, JobCard, JobCardItem, Vehicle
from app.models.tracking import ServiceNote, ServiceStatusLog

__all__ = [
    "Branch",
    "Role",
    "User",
    "Customer",
    "Vehicle",
    "JobCard",
    "JobCardItem",
    "ServiceStatusLog",
    "ServiceNote",
    "Invoice",
    "Payment",
]
