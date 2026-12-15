"""Shared identity, timestamps and validated updates for HBnB entities."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import reconstructor

from app.extensions import db


def utcnow():
    """Use UTC for timestamps, including SQLite's timezone-free values."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def text(value, limit=None, optional=False):
    """Normalize text and enforce required fields and length limits."""
    if optional and value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Expected a string")
    value = value.strip()
    if not optional and not value:
        raise ValueError("A non-empty string is required")
    if limit is not None and len(value) > limit:
        raise ValueError(f"Maximum length is {limit} characters")
    return value


class BaseModel(db.Model):
    """Share columns without creating a base table."""

    __abstract__ = True
    _checks = {}
    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid4()))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow,
                           onupdate=utcnow)

    def __init__(self, **values):
        self.id = str(uuid4())
        self.created_at = self.updated_at = utcnow()
        self._ready = False
        for key, value in values.items():
            setattr(self, key, value)
        self._ready = True

    @reconstructor
    def _loaded(self):
        self._ready = True

    def __setattr__(self, key, value):
        if key in ("id", "created_at") and getattr(self, "_ready", False):
            raise AttributeError(f"{key} is immutable")
        if key in self._checks:
            value = self._checks[key](value)
        super().__setattr__(key, value)

    def save(self):
        """Mark an object changed. The repository owns the transaction."""
        self.updated_at = utcnow()

    def update(self, data):
        """Validate the full patch before committing any change."""
        if not isinstance(data, dict):
            raise ValueError("Expected a dictionary")
        changes = {}
        for key, value in data.items():
            if key not in self._checks:
                raise ValueError(f"Unknown or protected field: {key}")
            changes[key] = self._checks[key](value)
        for key, value in changes.items():
            setattr(self, key, value)
        if changes:
            self.save()
