"""Represent a user's review of one place."""
from .base_model import BaseModel, Field, text
from .place import Place
from .user import User


def rating_value(value):
    """Accept only integer ratings on the five-point scale."""
    if type(value) is not int or not 1 <= value <= 5:
        raise ValueError("Expected an integer from 1 to 5")
    return value


class Review(BaseModel):
    """Associate validated review text and a rating with a place and user."""

    text = Field(text)
    rating = Field(rating_value)

    __abstract__ = True  # Still stored in memory.

    def __init__(self, text, rating, place, user):
        if not isinstance(place, Place) or not isinstance(user, User):
            raise ValueError("A review requires a Place and a User")
        super().__init__(text=text, rating=rating)
        self._place = place
        self._user = user
        self._user_id = user.id
        place.add_review(self)

    @property
    def place(self):
        return self._place

    @property
    def user(self):
        return self._user

    @property
    def place_id(self):
        return self.place.id

    @property
    def user_id(self):
        return self._user_id
