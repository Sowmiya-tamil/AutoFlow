"""Billing and payment models (owned by Module 4: billing)."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, Index

from app.constants import InvoiceStatus, PaymentMethod, PaymentStatus
from app.extensions import db
from app.models.base import TimestampMixin, utcnow


class Invoice(TimestampMixin, db.Model):
    __tablename__ = "invoices"
    __table_args__ = (
        Index("ix_invoices_branch_status_issued", "branch_id", "status", "issued_at"),
        CheckConstraint("tax_rate >= 0", name="ck_invoices_tax_rate_non_negative"),
        CheckConstraint("discount_amount >= 0", name="ck_invoices_discount_non_negative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(32), unique=True, nullable=False, index=True)
    job_card_id = db.Column(
        db.Integer,
        db.ForeignKey("job_cards.id"),
        unique=True,
        nullable=False,
        index=True,
    )
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False, index=True)

    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    # Tax rate is configurable via DEFAULT_TAX_RATE env/config and overridable per invoice
    tax_rate = db.Column(db.Numeric(5, 2), nullable=False, default=Decimal("18.00"))
    tax_amount = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    discount_amount = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    total_amount = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    amount_paid = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    status = db.Column(
        db.String(24),
        nullable=False,
        default=InvoiceStatus.DRAFT.value,
        index=True,
    )
    issued_at = db.Column(db.DateTime(timezone=True), nullable=True)
    due_at = db.Column(db.DateTime(timezone=True), nullable=True)

    branch = db.relationship("Branch", back_populates="invoices")
    job_card = db.relationship("JobCard", back_populates="invoice")
    payments = db.relationship(
        "Payment",
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="Payment.paid_at.asc()",
    )

    def __repr__(self) -> str:
        return f"<Invoice {self.invoice_number} [{self.status}]>"


class Payment(db.Model):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        Index("ix_payments_invoice_paid", "invoice_id", "paid_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(
        db.Integer,
        db.ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recorded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    payment_method = db.Column(
        db.String(24),
        nullable=False,
        default=PaymentMethod.CASH.value,
    )
    payment_status = db.Column(
        db.String(24),
        nullable=False,
        default=PaymentStatus.COMPLETED.value,
    )
    reference_no = db.Column(db.String(80), unique=True, nullable=False, index=True)
    paid_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    invoice = db.relationship("Invoice", back_populates="payments")
    recorded_by = db.relationship("User")

    def __repr__(self) -> str:
        return f"<Payment id={self.id} invoice={self.invoice_id} amount={self.amount}>"
