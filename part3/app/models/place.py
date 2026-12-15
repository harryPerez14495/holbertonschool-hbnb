"""Manage listings and their relationships with owners and amenities."""
from math import isfinite

from .amenity import Amenity
from .base_model import BaseModel, Field, text
from .user import User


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

    title = Field(lambda value: text(value, 100))
    description = Field(lambda value: text(value, optional=True))
    price = Field(number)
    latitude = Field(lambda value: number(value, 90))
    longitude = Field(lambda value: number(value, 180))

    __abstract__ = True  # Still stored in memory.

    def __init__(self, title, description=None, price=None, latitude=None,
                 longitude=None, owner=None):
        if not isinstance(owner, User):
            raise ValueError("Owner must be a User")
        super().__init__(title=title, description=description, price=price,
                         latitude=latitude, longitude=longitude)
        self._owner = owner
        self._owner_id = owner.id
        self._reviews = {}
        self._amenities = {}
        owner._places[self.id] = self

    @property
    def owner(self):
        return self._owner

    @property
    def owner_id(self):
        return self._owner_id

    @property
    def reviews(self):
        return list(self._reviews.values())

    @property
    def amenities(self):
        return list(self._amenities.values())

    def add_amenity(self, amenity):
        """Link an amenity once, on both sides."""
        if not isinstance(amenity, Amenity):
            raise ValueError("Expected an Amenity")
        if amenity.id not in self._amenities:
            self._amenities[amenity.id] = amenity
            amenity._places[self.id] = self
            self.save()

    def remove_amenity(self, amenity):
        """Remove the link without deleting the shared amenity."""
        if not isinstance(amenity, Amenity):
            raise ValueError("Expected an Amenity")
        if self._amenities.pop(amenity.id, None) is not None:
            amenity._places.pop(self.id, None)
            self.save()

    def add_review(self, review):
        """Link a review to this listing and its author exactly once."""
        from .review import Review

        if not isinstance(review, Review) or review.place is not self:
            raise ValueError("Expected a review for this place")
        if review.id not in self._reviews:
            self._reviews[review.id] = review
            review.user._reviews[review.id] = review
            self.save()

    def remove_review(self, review):
        """Unlist a review from this place and its author."""
        from .review import Review

        if not isinstance(review, Review) or review.place is not self:
            raise ValueError("Expected a review for this place")
        if self._reviews.pop(review.id, None) is not None:
            review.user._reviews.pop(review.id, None)
            self.save()
