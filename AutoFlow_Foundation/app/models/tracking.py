"""Real-time service tracking audit models (owned by Module 2: tracking)."""

from sqlalchemy import Index

from app.extensions import db
from app.models.base import utcnow


class ServiceStatusLog(db.Model):
    __tablename__ = "service_status_logs"
    __table_args__ = (
        Index("ix_status_logs_job_changed", "job_card_id", "changed_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    job_card_id = db.Column(
        db.Integer,
        db.ForeignKey("job_cards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    changed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    from_status = db.Column(db.String(32), nullable=True)
    to_status = db.Column(db.String(32), nullable=False)
    remarks = db.Column(db.Text, nullable=False, default="")
    changed_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    job_card = db.relationship("JobCard", back_populates="status_logs")
    changed_by = db.relationship("User")

    def __repr__(self) -> str:
        return f"<ServiceStatusLog job={self.job_card_id} {self.from_status}->{self.to_status}>"


class ServiceNote(db.Model):
    __tablename__ = "service_notes"

    id = db.Column(db.Integer, primary_key=True)
    job_card_id = db.Column(
        db.Integer,
        db.ForeignKey("job_cards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    note_text = db.Column(db.Text, nullable=False)
    is_customer_visible = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    job_card = db.relationship("JobCard", back_populates="notes")
    author = db.relationship("User")

    def __repr__(self) -> str:
        return f"<ServiceNote id={self.id} job={self.job_card_id}>"
