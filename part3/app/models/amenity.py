"""Represent a feature shared by multiple places."""
from app.extensions import db
from .base_model import BaseModel, text


class Amenity(BaseModel):
    """Describe an amenity and expose its associated places."""

    __tablename__ = "amenities"
    name = db.Column(db.String(50), nullable=False, unique=True)
    _checks = {"name": lambda value: text(value, 50)}

    def __init__(self, name):
        super().__init__(name=name)

    places = db.relationship("Place", secondary="place_amenity",
                             back_populates="amenities", order_by="Place.created_at",
                             passive_deletes=True)
