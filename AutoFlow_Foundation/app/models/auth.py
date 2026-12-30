"""Authentication & RBAC models (owned by Module 2: tracking)."""

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.constants import RoleName
from app.extensions import db
from app.models.base import TimestampMixin


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False, default="")

    users = db.relationship("User", back_populates="role", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Role {self.name}>"


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branches.id"), nullable=True, index=True)

    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    role = db.relationship("Role", back_populates="users")
    branch = db.relationship("Branch", back_populates="users")

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def role_name(self) -> str:
        return self.role.name if self.role else ""

    def has_role(self, *roles: str | RoleName) -> bool:
        allowed = {r.value if isinstance(r, RoleName) else str(r) for r in roles}
        return self.role_name in allowed

    def can_access_branch(self, branch_id: int) -> bool:
        if self.role_name == RoleName.ADMIN.value:
            return True
        return self.branch_id == branch_id

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role_name})>"
