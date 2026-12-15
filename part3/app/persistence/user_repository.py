"""SQL operations specific to HBnB accounts."""
from sqlalchemy.exc import IntegrityError

from app.models.user import User, normalize_email
from .repository import SQLAlchemyRepository


class UserRepository(SQLAlchemyRepository):
    """Use the mapped user and normalize email searches consistently."""

    def __init__(self, session=None):
        super().__init__(User, session=session)

    def get_user_by_email(self, email):
        return self.get_by_attribute("email", normalize_email(email))

    def add(self, obj):
        try:
            super().add(obj)
        except IntegrityError as exc:
            raise ValueError("Account conflicts with stored data") from exc

    def update(self, obj_id, data):
        try:
            super().update(obj_id, data)
        except IntegrityError as exc:
            raise ValueError("Account conflicts with stored data") from exc
