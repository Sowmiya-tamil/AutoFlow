"""Shared enumerations, status transition rules, and constants."""

from enum import StrEnum


class RoleName(StrEnum):
    ADMIN = "admin"
    BRANCH_MANAGER = "branch_manager"
    SERVICE_ADVISOR = "service_advisor"
    MECHANIC = "mechanic"
    CASHIER = "cashier"


class JobCardStatus(StrEnum):
    # Primary customer-facing workflow stages
    RECEIVED = "received"
    IN_PROGRESS = "in_progress"
    READY_FOR_DELIVERY = "ready_for_delivery"
    DELIVERED = "delivered"

    # Optional internal / auxiliary statuses
    DIAGNOSING = "diagnosing"
    AWAITING_PARTS = "awaiting_parts"
    QUALITY_CHECK = "quality_check"
    CANCELLED = "cancelled"


PRIMARY_WORKFLOW_STAGES: tuple[JobCardStatus, ...] = (
    JobCardStatus.RECEIVED,
    JobCardStatus.IN_PROGRESS,
    JobCardStatus.READY_FOR_DELIVERY,
    JobCardStatus.DELIVERED,
)

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    JobCardStatus.RECEIVED: {
        JobCardStatus.IN_PROGRESS,
        JobCardStatus.DIAGNOSING,
        JobCardStatus.CANCELLED,
    },
    JobCardStatus.DIAGNOSING: {
        JobCardStatus.AWAITING_PARTS,
        JobCardStatus.IN_PROGRESS,
        JobCardStatus.CANCELLED,
    },
    JobCardStatus.AWAITING_PARTS: {
        JobCardStatus.IN_PROGRESS,
        JobCardStatus.CANCELLED,
    },
    JobCardStatus.IN_PROGRESS: {
        JobCardStatus.READY_FOR_DELIVERY,
        JobCardStatus.AWAITING_PARTS,
        JobCardStatus.QUALITY_CHECK,
        JobCardStatus.CANCELLED,
    },
    JobCardStatus.QUALITY_CHECK: {
        JobCardStatus.IN_PROGRESS,
        JobCardStatus.READY_FOR_DELIVERY,
    },
    JobCardStatus.READY_FOR_DELIVERY: {JobCardStatus.DELIVERED},
    JobCardStatus.DELIVERED: set(),
    JobCardStatus.CANCELLED: set(),
}


class JobPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class ItemType(StrEnum):
    LABOR = "labor"
    PART = "part"


class InvoiceStatus(StrEnum):
    DRAFT = "draft"
    ISSUED = "issued"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    VOID = "void"


class PaymentMethod(StrEnum):
    CASH = "cash"
    CARD = "card"
    UPI = "upi"
    BANK_TRANSFER = "bank_transfer"


class PaymentStatus(StrEnum):
    COMPLETED = "completed"
    REFUNDED = "refunded"
    FAILED = "failed"
