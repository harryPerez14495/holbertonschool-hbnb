"""Represent a user's review of one place."""
from sqlalchemy.orm import reconstructor

from app.extensions import db
from .base_model import BaseModel, text as validate_text
from .place import Place
from .user import User


def rating_value(value):
    """Accept only integer ratings on the five-point scale."""
    if type(value) is not int or not 1 <= value <= 5:
        raise ValueError("Expected an integer from 1 to 5")
    return value


class Review(BaseModel):
    """Associate validated review text and a rating with a place and user."""

    __tablename__ = "reviews"
    text = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.CheckConstraint("rating BETWEEN 1 AND 5"),)
    _checks = {"text": validate_text, "rating": rating_value}

    def __init__(self, text, rating, place=None, user=None):
        super().__init__(text=text, rating=rating)
        self._init_links()
        if place is None and user is None:
            return
        if not isinstance(place, Place) or not isinstance(user, User):
            raise ValueError("A review requires a Place and a User")
        self._place = place
        self._user = user
        self._user_id = user.id
        place.add_review(self)

    @reconstructor
    def _init_links(self):
        self._ready = True
        self._place = self._user = self._user_id = None

    @property
    def place(self):
        return self._place

    @property
    def user(self):
        return self._user

    @property
    def place_id(self):
        return self.place.id if self.place is not None else None

    @property
    def user_id(self):
        return self._user_id
