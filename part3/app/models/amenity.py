"""Represent a feature shared by multiple places."""
from sqlalchemy.orm import reconstructor

from app.extensions import db
from .base_model import BaseModel, text


class Amenity(BaseModel):
    """Describe an amenity and expose its associated places."""

    __tablename__ = "amenities"
    name = db.Column(db.String(50), nullable=False)
    _checks = {"name": lambda value: text(value, 50)}

    def __init__(self, name):
        super().__init__(name=name)
        self._init_links()

    @reconstructor
    def _init_links(self):
        self._ready = True
        self._places = {}

    @property
    def places(self):
        return list(self._places.values())
