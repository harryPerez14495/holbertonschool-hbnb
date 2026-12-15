"""Manage listings and their relationships with owners and amenities."""
from math import isfinite

from app.extensions import db
from .amenity import Amenity
from .base_model import BaseModel, text
from .user import User


place_amenity = db.Table(
    "place_amenity",
    db.Column("place_id", db.String(36),
              db.ForeignKey("places.id", ondelete="CASCADE"), primary_key=True),
    db.Column("amenity_id", db.String(36),
              db.ForeignKey("amenities.id", ondelete="CASCADE"), primary_key=True,
              index=True),
)


def number(value, bound=None):
    """Check prices and geographic coordinates, excluding booleans."""
    if type(value) not in (int, float):
        raise ValueError("Expected a number")
    if isinstance(value, float) and not isfinite(value):
        raise ValueError("Expected a finite number")
    if bound is None and value <= 0:
        raise ValueError("Price must be positive")
    if bound is not None and not -bound <= value <= bound:
        raise ValueError(f"Expected a value from {-bound} to {bound}")
    return value


class Place(BaseModel):
    """Represent a listing with one owner, reviews and shared amenities."""

    __tablename__ = "places"
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    __table_args__ = (
        db.CheckConstraint("price > 0"),
        db.CheckConstraint("latitude BETWEEN -90 AND 90"),
        db.CheckConstraint("longitude BETWEEN -180 AND 180"),
    )
    _checks = {
        "title": lambda value: text(value, 100),
        "description": lambda value: text(value, optional=True),
        "price": number,
        "latitude": lambda value: number(value, 90),
        "longitude": lambda value: number(value, 180),
    }

    owner_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="RESTRICT"),
                         nullable=False, index=True)
    owner = db.relationship("User", back_populates="places", lazy="joined")
    reviews = db.relationship("Review", back_populates="place",
                              cascade="all, delete-orphan", passive_deletes=True,
                              order_by="Review.created_at", lazy="selectin")
    amenities = db.relationship("Amenity", secondary=place_amenity,
                                back_populates="places", passive_deletes=True,
                                order_by="Amenity.created_at", lazy="selectin")

    def __init__(self, title, description=None, price=None, latitude=None,
                 longitude=None, owner=None, owner_id=None):
        if owner is not None:
            if not isinstance(owner, User) or owner_id not in (None, owner.id):
                raise ValueError("Invalid owner")
            owner_id = owner.id
        if not isinstance(owner_id, str) or not owner_id.strip():
            raise ValueError("Owner required")
        super().__init__(title=title, description=description, price=price,
                         latitude=latitude, longitude=longitude, owner_id=owner_id)
        if owner is not None:
            self.owner = owner

    def update(self, data):
        """Validate scalars and replace the collection in one transaction."""
        if not isinstance(data, dict):
            raise ValueError("Expected a dictionary")
        changes = data.copy()
        if "amenities" not in changes:
            return super().update(changes)
        items = changes.pop("amenities")
        if not isinstance(items, list) or not all(isinstance(a, Amenity) for a in items):
            raise ValueError("Expected resolved amenities")
        if len({a.id for a in items}) != len(items):
            raise ValueError("Duplicate amenity")
        super().update(changes)
        self.amenities = items
        self.save()

    def add_amenity(self, amenity):
        if not isinstance(amenity, Amenity):
            raise ValueError("Expected an Amenity")
        if amenity not in self.amenities:
            self.amenities.append(amenity)
            self.save()

    def remove_amenity(self, amenity):
        if not isinstance(amenity, Amenity):
            raise ValueError("Expected an Amenity")
        if amenity in self.amenities:
            self.amenities.remove(amenity)
            self.save()

    def add_review(self, review):
        from .review import Review
        if not isinstance(review, Review) or review.place is not self:
            raise ValueError("Expected a review for this place")
        if review not in self.reviews:
            self.reviews.append(review)

    def remove_review(self, review):
        from .review import Review
        if not isinstance(review, Review) or review.place is not self:
            raise ValueError("Expected a review for this place")
        review.place = None
        review.user = None
