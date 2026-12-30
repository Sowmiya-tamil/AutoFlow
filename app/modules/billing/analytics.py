"""Multi-branch KPI, revenue, payment method, and service analytics (Module 4).

All figures are computed from actual SQLite records using Decimal arithmetic
and strictly respect the authenticated user's branch permissions.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.constants import InvoiceStatus, JobCardStatus, PaymentMethod, PaymentStatus, RoleName
from app.errors import AppError
from app.models.billing import Invoice, Payment
from app.models.branch import Branch
from app.models.operations import JobCard

TWO_DP = Decimal("0.01")
COMPLETED_JOB_STATUSES = {
    JobCardStatus.READY_FOR_DELIVERY.value,
    JobCardStatus.DELIVERED.value,
}


def _scope_branch_id(user, requested_branch_id: int | None) -> int | None:
    if user.has_role(RoleName.ADMIN):
        return requested_branch_id
    if requested_branch_id is not None and not user.can_access_branch(requested_branch_id):
        raise AppError("FORBIDDEN", "Access to this branch analytics is denied.", 403)
    return user.branch_id


def _d(value) -> Decimal:
    return Decimal(str(value or "0.00")).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def get_summary(user, *, branch_id: int | None = None) -> dict[str, Any]:
    scoped_branch = _scope_branch_id(user, branch_id)

    inv_query = Invoice.query.filter(Invoice.status != InvoiceStatus.VOID.value)
    jc_query = JobCard.query
    if scoped_branch is not None:
        inv_query = inv_query.filter(Invoice.branch_id == scoped_branch)
        jc_query = jc_query.filter(JobCard.branch_id == scoped_branch)

    invoices = inv_query.all()
    job_cards = jc_query.all()

    total_invoiced = sum((_d(i.total_amount) for i in invoices), Decimal("0.00"))
    total_collected = sum((_d(i.amount_paid) for i in invoices), Decimal("0.00"))
    outstanding = max(Decimal("0.00"), (total_invoiced - total_collected).quantize(TWO_DP))
    pending_payments = sum(
        1 for i in invoices if i.status in {InvoiceStatus.ISSUED.value, InvoiceStatus.PARTIALLY_PAID.value}
    )
    completed_services = sum(1 for jc in job_cards if jc.status in COMPLETED_JOB_STATUSES)

    return {
        "total_invoices": len(invoices),
        "total_invoiced": f"{total_invoiced:.2f}",
        "total_collected": f"{total_collected:.2f}",
        "outstanding_amount": f"{outstanding:.2f}",
        "pending_payments": pending_payments,
        "total_completed_services": completed_services,
        "branch_scope": scoped_branch,
    }


def get_branch_analytics(user) -> list[dict[str, Any]]:
    branch_query = Branch.query.filter_by(is_active=True)
    if not user.has_role(RoleName.ADMIN):
        branch_query = branch_query.filter_by(id=user.branch_id)
    branches = branch_query.order_by(Branch.name.asc()).all()

    results = []
    for branch in branches:
        invoices = Invoice.query.filter(
            Invoice.branch_id == branch.id,
            Invoice.status != InvoiceStatus.VOID.value,
        ).all()
        completed_jobs = JobCard.query.filter(
            JobCard.branch_id == branch.id,
            JobCard.status.in_(COMPLETED_JOB_STATUSES),
        ).count()

        revenue = sum((_d(i.total_amount) for i in invoices), Decimal("0.00"))
        collected = sum((_d(i.amount_paid) for i in invoices), Decimal("0.00"))
        outstanding = max(Decimal("0.00"), (revenue - collected).quantize(TWO_DP))

        results.append(
            {
                "branch_id": branch.id,
                "branch_code": branch.code,
                "branch_name": branch.name,
                "city": branch.city,
                "invoice_count": len(invoices),
                "revenue": f"{revenue:.2f}",
                "collected_amount": f"{collected:.2f}",
                "outstanding_amount": f"{outstanding:.2f}",
                "completed_job_cards": completed_jobs,
            }
        )
    return results


def _bucket_label(dt: datetime, period: str) -> str:
    if period == "monthly":
        return dt.strftime("%Y-%m")
    if period == "weekly":
        iso_year, iso_week, _ = dt.isocalendar()
        return f"{iso_year}-W{iso_week:02d}"
    return dt.strftime("%Y-%m-%d")


def get_revenue_trend(
    user,
    *,
    branch_id: int | None = None,
    period: str = "daily",
    days: int = 30,
) -> dict[str, Any]:
    scoped_branch = _scope_branch_id(user, branch_id)
    period = period.lower() if period.lower() in {"daily", "weekly", "monthly"} else "daily"
    days = max(1, min(days, 365))
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    query = (
        Payment.query.join(Invoice, Payment.invoice_id == Invoice.id)
        .filter(
            Payment.payment_status == PaymentStatus.COMPLETED.value,
            Payment.paid_at >= cutoff,
            Invoice.status != InvoiceStatus.VOID.value,
        )
    )
    if scoped_branch is not None:
        query = query.filter(Invoice.branch_id == scoped_branch)

    buckets: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for p in query.order_by(Payment.paid_at.asc()).all():
        key = _bucket_label(p.paid_at, period)
        buckets[key] = (buckets[key] + _d(p.amount)).quantize(TWO_DP)

    series = [{"period": k, "revenue": f"{v:.2f}"} for k, v in sorted(buckets.items())]
    total_revenue = sum((buckets[k] for k in buckets), Decimal("0.00"))

    return {
        "period": period,
        "days": days,
        "total_revenue": f"{total_revenue:.2f}",
        "series": series,
    }


def get_payment_method_breakdown(user, *, branch_id: int | None = None) -> list[dict[str, Any]]:
    scoped_branch = _scope_branch_id(user, branch_id)

    query = (
        Payment.query.join(Invoice, Payment.invoice_id == Invoice.id)
        .filter(
            Payment.payment_status == PaymentStatus.COMPLETED.value,
            Invoice.status != InvoiceStatus.VOID.value,
        )
    )
    if scoped_branch is not None:
        query = query.filter(Invoice.branch_id == scoped_branch)

    totals: dict[str, Decimal] = {m.value: Decimal("0.00") for m in PaymentMethod}
    counts: dict[str, int] = {m.value: 0 for m in PaymentMethod}

    for p in query.all():
        totals[p.payment_method] = (totals.get(p.payment_method, Decimal("0.00")) + _d(p.amount)).quantize(TWO_DP)
        counts[p.payment_method] = counts.get(p.payment_method, 0) + 1

    return [
        {
            "payment_method": method,
            "count": counts[method],
            "amount": f"{totals[method]:.2f}",
        }
        for method in sorted(totals.keys())
    ]


def get_service_metrics(user, *, branch_id: int | None = None) -> dict[str, Any]:
    scoped_branch = _scope_branch_id(user, branch_id)
    query = JobCard.query
    if scoped_branch is not None:
        query = query.filter(JobCard.branch_id == scoped_branch)

    job_cards = query.all()
    by_status: dict[str, int] = defaultdict(int)
    monthly_volume: dict[str, int] = defaultdict(int)

    for jc in job_cards:
        by_status[jc.status] += 1
        if jc.created_at:
            monthly_volume[jc.created_at.strftime("%Y-%m")] += 1

    return {
        "total_job_cards": len(job_cards),
        "received_count": by_status[JobCardStatus.RECEIVED.value],
        "in_progress_count": by_status[JobCardStatus.IN_PROGRESS.value],
        "completed_count": (
            by_status[JobCardStatus.READY_FOR_DELIVERY.value]
            + by_status[JobCardStatus.DELIVERED.value]
        ),
        "delivered_count": by_status[JobCardStatus.DELIVERED.value],
        "status_distribution": dict(by_status),
        "volume_by_period": [
            {"period": k, "count": v} for k, v in sorted(monthly_volume.items())
        ],
    }
