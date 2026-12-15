"""Shared identity, timestamps and validated updates for HBnB entities."""
from datetime import datetime, timezone
from uuid import uuid4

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


class Field:
    """Validate model attributes on both construction and reassignment."""

    def __init__(self, validate):
        self.validate = validate

    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        return obj.__dict__[self.name]

    def checked(self, value):
        try:
            return self.validate(value)
        except ValueError as error:
            raise ValueError(f"{self.name}: {error}") from error

    def __set__(self, obj, value):
        obj.__dict__[self.name] = self.checked(value)
        if obj._ready:
            obj.save()


class BaseModel(db.Model):
    """Share columns without creating a base table."""

    __abstract__ = True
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

    def __setattr__(self, key, value):
        if key in ("id", "created_at") and getattr(self, "_ready", False):
            raise AttributeError(f"{key} is immutable")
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
            field = getattr(type(self), key, None) if isinstance(key, str) else None
            if not isinstance(field, Field):
                raise ValueError(f"Unknown or protected field: {key}")
            changes[key] = field.checked(value)
        if changes:
            self.__dict__.update(changes)
            self.save()
