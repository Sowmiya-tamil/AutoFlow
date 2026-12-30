"""Shared Branch anchor model used across all four modules."""

from app.extensions import db
from app.models.base import TimestampMixin


class Branch(TimestampMixin, db.Model):
    __tablename__ = "branches"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    city = db.Column(db.String(80), nullable=False)
    address = db.Column(db.String(255), nullable=False, default="")
    phone = db.Column(db.String(30), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    users = db.relationship("User", back_populates="branch", lazy="dynamic")
    customers = db.relationship("Customer", back_populates="branch", lazy="dynamic")
    job_cards = db.relationship("JobCard", back_populates="branch", lazy="dynamic")
    invoices = db.relationship("Invoice", back_populates="branch", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Branch {self.code}: {self.name}>"
