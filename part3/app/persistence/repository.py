"""Shared persistence contract and its memory and SQL implementations."""
from abc import ABC, abstractmethod
from contextlib import contextmanager

from sqlalchemy import select

from app.extensions import db


class Repository(ABC):
    """Expose the operations required by the service layer."""

    @abstractmethod
    def add(self, obj):
        """Store an object identified by its id."""

    @abstractmethod
    def get(self, obj_id):
        """Find one object by id."""

    @abstractmethod
    def get_all(self):
        """List all stored objects."""

    @abstractmethod
    def update(self, obj_id, data):
        """Apply changes through the object's update method."""

    @staticmethod
    def _apply_update(obj, data):
        """Preserve model validation and hashing in both repositories."""
        if not isinstance(data, dict) or "id" in data:
            raise ValueError("Expected a dictionary without an id")
        if "password" in data and hasattr(obj, "update_credentials"):
            obj.update_credentials(data)
        else:
            obj.update(data)

    @abstractmethod
    def delete(self, obj_id):
        """Remove an object by id."""

    @abstractmethod
    def get_by_attribute(self, attr_name, attr_value):
        """Find the first object matching an attribute."""


class InMemoryRepository(Repository):
    """Keep objects in a dictionary for the lifetime of this instance."""

    def __init__(self):
        self._storage = {}

    def add(self, obj):
        """Require a nonempty id and prevent accidental replacement."""
        key = getattr(obj, "id", None)
        if key is None or key == "":
            raise ValueError("An object must have an id")
        if key in self._storage:
            raise ValueError("Duplicate id")
        self._storage[key] = obj

    def get(self, obj_id):
        """Return the object or None when its id is unknown."""
        return self._storage.get(obj_id)

    def get_all(self):
        """Return a snapshot of the stored object references."""
        return list(self._storage.values())

    def update(self, obj_id, data):
        """Delegate domain validation to the model and protect its id."""
        obj = self.get(obj_id)
        if obj is None:
            return
        self._apply_update(obj, data)

    def delete(self, obj_id):
        """Discard an object if present."""
        self._storage.pop(obj_id, None)

    def get_by_attribute(self, attr_name, attr_value):
        """Return the first matching object or None."""
        missing = object()
        for obj in self._storage.values():
            if getattr(obj, attr_name, missing) == attr_value:
                return obj
        return None


class SQLAlchemyRepository(Repository):
    """Use a mapped model and an application-scoped or injected session."""

    def __init__(self, model, session=None):
        self.model = model
        self.session = db.session if session is None else session

    @contextmanager
    def _write(self):
        """Roll back failed validation, flushes and commits before reuse."""
        try:
            yield
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise

    def add(self, obj):
        """Insert a new entity with an application-assigned id."""
        if not isinstance(obj, self.model) or getattr(obj, "id", None) in (None, ""):
            raise ValueError("Expected a model instance with an id")
        with self._write():
            self.session.add(obj)

    def get(self, obj_id):
        """Return one instance or None by primary key."""
        return self.session.get(self.model, obj_id)

    def get_all(self):
        """Return all instances as a list."""
        return self.session.scalars(select(self.model)).all()

    def get_by_attribute(self, attr_name, attr_value):
        """Bind the value as a query parameter using a mapped column name."""
        if attr_name not in self.model.__mapper__.column_attrs:
            return None
        statement = select(self.model).filter_by(**{attr_name: attr_value})
        return self.session.scalars(statement.limit(1)).first()

    def update(self, obj_id, data):
        """Apply a validated change to the tracked instance."""
        obj = self.get(obj_id)
        if obj is not None:
            with self._write():
                self._apply_update(obj, data)

    def delete(self, obj_id):
        """Delete an existing entity or ignore an unknown id."""
        obj = self.get(obj_id)
        if obj is not None:
            with self._write():
                self.session.delete(obj)
            # Drop stale reverse collections after database cascades.
            self.session.expire_all()
