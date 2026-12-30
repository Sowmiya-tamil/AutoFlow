"""Customer, Vehicle, JobCard, and JobCardItem models (owned by Module 1: operations)."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, Index

from app.constants import ItemType, JobCardStatus, JobPriority
from app.extensions import db
from app.models.base import SoftDeleteMixin, TimestampMixin


class Customer(SoftDeleteMixin, TimestampMixin, db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False, index=True)

    full_name = db.Column(db.String(120), nullable=False, index=True)
    phone = db.Column(db.String(25), unique=True, nullable=False, index=True)
    email = db.Column(db.String(180), nullable=True)
    address = db.Column(db.String(255), nullable=False, default="")

    branch = db.relationship("Branch", back_populates="customers")
    vehicles = db.relationship("Vehicle", back_populates="customer", lazy="dynamic")
    job_cards = db.relationship("JobCard", back_populates="customer", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Customer {self.id}: {self.full_name}>"


class Vehicle(SoftDeleteMixin, TimestampMixin, db.Model):
    __tablename__ = "vehicles"

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)

    registration_no = db.Column(db.String(30), unique=True, nullable=False, index=True)
    make = db.Column(db.String(60), nullable=False)
    model = db.Column(db.String(60), nullable=False)
    year = db.Column(db.Integer, nullable=True)
    color = db.Column(db.String(40), nullable=False, default="")
    vin = db.Column(db.String(50), unique=True, nullable=True)
    fuel_type = db.Column(db.String(30), nullable=False, default="petrol")
    odometer_km = db.Column(db.Integer, nullable=False, default=0)

    customer = db.relationship("Customer", back_populates="vehicles")
    job_cards = db.relationship("JobCard", back_populates="vehicle", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Vehicle {self.registration_no}: {self.make} {self.model}>"


class JobCard(TimestampMixin, db.Model):
    __tablename__ = "job_cards"
    __table_args__ = (
        Index("ix_job_cards_branch_status", "branch_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    job_number = db.Column(db.String(32), unique=True, nullable=False, index=True)

    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id"), nullable=False, index=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey("vehicles.id"), nullable=False, index=True)

    assigned_mechanic_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    status = db.Column(
        db.String(32),
        nullable=False,
        default=JobCardStatus.RECEIVED.value,
        index=True,
    )
    priority = db.Column(
        db.String(20),
        nullable=False,
        default=JobPriority.NORMAL.value,
    )
    bay_number = db.Column(db.String(20), nullable=True)
    complaint_summary = db.Column(db.Text, nullable=False, default="")

    estimated_completion = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    delivered_at = db.Column(db.DateTime(timezone=True), nullable=True)

    branch = db.relationship("Branch", back_populates="job_cards")
    customer = db.relationship("Customer", back_populates="job_cards")
    vehicle = db.relationship("Vehicle", back_populates="job_cards")
    assigned_mechanic = db.relationship("User", foreign_keys=[assigned_mechanic_id])
    created_by = db.relationship("User", foreign_keys=[created_by_id])

    items = db.relationship(
        "JobCardItem",
        back_populates="job_card",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    status_logs = db.relationship(
        "ServiceStatusLog",
        back_populates="job_card",
        cascade="all, delete-orphan",
        order_by="ServiceStatusLog.changed_at.asc()",
    )
    notes = db.relationship(
        "ServiceNote",
        back_populates="job_card",
        cascade="all, delete-orphan",
        order_by="ServiceNote.created_at.asc()",
    )
    invoice = db.relationship("Invoice", back_populates="job_card", uselist=False)

    def __repr__(self) -> str:
        return f"<JobCard {self.job_number} [{self.status}]>"


class JobCardItem(TimestampMixin, db.Model):
    __tablename__ = "job_card_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_job_card_items_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_job_card_items_unit_price_non_negative"),
    )

    id = db.Column(db.Integer, primary_key=True)
    job_card_id = db.Column(
        db.Integer,
        db.ForeignKey("job_cards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    item_type = db.Column(db.String(20), nullable=False, default=ItemType.LABOR.value)
    description = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Numeric(10, 2), nullable=False, default=Decimal("1.00"))
    unit_price = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    line_total = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"))

    job_card = db.relationship("JobCard", back_populates="items")

    def __repr__(self) -> str:
        return f"<JobCardItem {self.id} ({self.item_type}): {self.description}>"
