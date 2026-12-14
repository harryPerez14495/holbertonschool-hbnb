"""Represent a person who can own places and write reviews."""
import re

from werkzeug.security import generate_password_hash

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

    def __init__(self, first_name, last_name, email, is_admin=False,
                 password=None):
        super().__init__(first_name=first_name, last_name=last_name,
                         email=email, is_admin=is_admin)
        self._password_hash = None
        if password is not None:
            if (not isinstance(password, str) or not password.strip()
                    or len(password) > 256):
                raise ValueError("Invalid password")
            self._password_hash = generate_password_hash(
                password, method="pbkdf2:sha256:600000")
        self._places = {}
        self._reviews = {}

    @property
    def places(self):
        return list(self._places.values())

    @property
    def reviews(self):
        return list(self._reviews.values())
