"""Represent a person who can own places and write reviews."""
import re

from sqlalchemy.orm import reconstructor, validates

from app.extensions import db, password_hasher

from .base_model import BaseModel, text


def normalize_email(value):
    """Validate a conventional address and normalize for lookup."""
    value = text(value, 254).lower()
    local, _, domain = value.partition("@")
    if not re.fullmatch(r"[a-z0-9_+.%'-]{1,64}", local):
        raise ValueError("Invalid email")
    if local.startswith(".") or local.endswith(".") or ".." in local:
        raise ValueError("Invalid email")
    labels = domain.split(".")
    if len(labels) < 2 or not all(
        re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
        for label in labels
    ):
        raise ValueError("Invalid email domain")
    return value


def boolean(value):
    """Reject truthy strings and integer flags."""
    if not isinstance(value, bool):
        raise ValueError("Expected a boolean")
    return value


class User(BaseModel):
    """Store a profile and maintain its reverse relationships."""

    __tablename__ = "users"
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password = db.Column(db.String(128), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)

    @staticmethod
    def _checked(key, value):
        if key in ("first_name", "last_name"):
            return text(value, 50)
        if key == "email":
            return normalize_email(value)
        if key == "is_admin":
            return boolean(value)
        raise ValueError(f"Unknown or protected field: {key}")

    @validates("first_name", "last_name", "email", "is_admin")
    def _validate_field(self, key, value):
        return self._checked(key, value)

    def update(self, data):
        """Validate every value before assigning instrumented attributes."""
        if not isinstance(data, dict):
            raise ValueError("Expected a dictionary")
        changes = {k: self._checked(k, v) for k, v in data.items()}
        for key, value in changes.items():
            setattr(self, key, value)
        if changes:
            self.save()

    def __init__(self, first_name, last_name, email, password, is_admin=False):
        super().__init__(first_name=first_name, last_name=last_name,
                         email=email, is_admin=is_admin)
        self._set_hash(self._updated_hash(password))
        self._init_links()

    @reconstructor
    def _init_links(self):
        """SQLAlchemy skips __init__ when loading rows."""
        self._ready = True
        self._places = {}
        self._reviews = {}

    @staticmethod
    def _validate_password(password):
        """Enforce bcrypt's byte limit without changing the original text."""
        if not isinstance(password, str) or not password.strip():
            raise ValueError("Password must be a non-blank string")
        try:
            size = len(password.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Invalid password encoding") from None
        if size > 72:
            raise ValueError("Password exceeds 72 UTF-8 bytes")

    @classmethod
    def _updated_hash(cls, password):
        """Generate a newly salted bcrypt hash for the repository."""
        cls._validate_password(password)
        return password_hasher().generate_password_hash(password).decode("utf-8")

    @property
    def _password_hash(self):
        return self.password

    def __setattr__(self, key, value):
        if key == "password":
            raise AttributeError("Use hash_password to change credentials")
        super().__setattr__(key, value)

    def _set_hash(self, hashed):
        super().__setattr__("password", hashed)

    def update_credentials(self, data):
        """Validate credentials and profile before storing either change."""
        fields = data.copy()
        hashed = self._updated_hash(fields.pop("password"))
        self.update(fields)
        self._set_hash(hashed)
        self.save()

    def hash_password(self, password):
        """Replace the credential only after successful validation."""
        self._set_hash(self._updated_hash(password))
        self.save()

    def verify_password(self, password):
        """Compare a candidate against the stored bcrypt hash."""
        try:
            self._validate_password(password)
            return password_hasher().check_password_hash(
                self._password_hash, password)
        except ValueError:
            return False

    @property
    def places(self):
        return list(self._places.values())

    @property
    def reviews(self):
        return list(self._reviews.values())
