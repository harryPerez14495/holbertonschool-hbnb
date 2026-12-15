"""Represent a person who can own places and write reviews."""
import re

from app.extensions import password_hasher

from .base_model import BaseModel, Field, text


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

    first_name = Field(lambda value: text(value, 50))
    last_name = Field(lambda value: text(value, 50))
    email = Field(normalize_email)
    is_admin = Field(boolean)

    def __init__(self, first_name, last_name, email, password, is_admin=False):
        super().__init__(first_name=first_name, last_name=last_name,
                         email=email, is_admin=is_admin)
        self._password_hash = self._updated_hash(password)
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
    def password(self):
        """Expose the hash for internal use only."""
        return self._password_hash

    def update_credentials(self, data):
        """Validate credentials and profile before storing either change."""
        fields = data.copy()
        hashed = self._updated_hash(fields.pop("password"))
        super().update(fields)
        self._password_hash = hashed
        self.save()

    def hash_password(self, password):
        """Replace the credential only after successful validation."""
        self._password_hash = self._updated_hash(password)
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
