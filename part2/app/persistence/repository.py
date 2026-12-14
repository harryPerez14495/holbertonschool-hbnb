"""Define a storage interface and a process-local implementation."""
from abc import ABC, abstractmethod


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
        if not isinstance(data, dict) or "id" in data:
            raise ValueError("Expected a dictionary without an id")
        obj.update(data)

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
