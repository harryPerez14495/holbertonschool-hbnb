"""Represent a user's review of one place."""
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
    user_id = db.Column(db.String(36), db.ForeignKey("users.id", ondelete="RESTRICT"),
                        nullable=False, index=True)
    place_id = db.Column(db.String(36), db.ForeignKey("places.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    __table_args__ = (
        db.CheckConstraint("rating BETWEEN 1 AND 5"),
        db.UniqueConstraint("user_id", "place_id", name="uq_review_user_place"),
    )
    user = db.relationship("User", back_populates="reviews")
    place = db.relationship("Place", back_populates="reviews")
    _checks = {"text": validate_text, "rating": rating_value}

    def __init__(self, text, rating, place=None, user=None, *, place_id=None,
                 user_id=None):
        if place is not None:
            if not isinstance(place, Place) or place_id not in (None, place.id):
                raise ValueError("Invalid place")
            place_id = place.id
        if user is not None:
            if not isinstance(user, User) or user_id not in (None, user.id):
                raise ValueError("Invalid user")
            user_id = user.id
        if not all(isinstance(v, str) and v.strip() for v in (place_id, user_id)):
            raise ValueError("A review requires a place and a user")
        if place is not None and place.owner_id == user_id:
            raise ValueError("Cannot review your own place")
        super().__init__(text=text, rating=rating, place_id=place_id, user_id=user_id)
        if place is not None:
            self.place = place
        if user is not None:
            self.user = user
