"""Represent a feature shared by multiple places."""
from .base_model import BaseModel, Field, text


class Amenity(BaseModel):
    """Describe an amenity and expose its associated places."""

    name = Field(lambda value: text(value, 50))

    __abstract__ = True  # Still stored in memory.

    def __init__(self, name):
        super().__init__(name=name)
        self._places = {}

    @property
    def places(self):
        return list(self._places.values())
