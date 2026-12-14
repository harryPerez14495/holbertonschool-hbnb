"""Shared identity, timestamps and validated updates for HBnB entities."""
from datetime import datetime, timezone
from uuid import uuid4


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


class BaseModel:
    """Give each entity an immutable UUID and UTC timestamps."""

    def __init__(self, **values):
        self._id = str(uuid4())
        self._created_at = self._updated_at = datetime.now(timezone.utc)
        self._ready = False
        for key, value in values.items():
            setattr(self, key, value)
        self._ready = True

    @property
    def id(self):
        return self._id

    @property
    def created_at(self):
        return self._created_at

    @property
    def updated_at(self):
        return self._updated_at

    def save(self):
        """Record when the entity last changed."""
        self._updated_at = datetime.now(timezone.utc)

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
