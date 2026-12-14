"""Coordinate access to the four HBnB repositories."""
from app.persistence.repository import InMemoryRepository


class HBnBFacade:
    """Provide a single service entry point for API resources."""

    def __init__(self, repository_factory=InMemoryRepository):
        self.user_repo = repository_factory()
        self.place_repo = repository_factory()
        self.review_repo = repository_factory()
        self.amenity_repo = repository_factory()

    def get_user(self, user_id):
        """Find a user by id."""
        return self.user_repo.get(user_id)

    def get_user_by_email(self, email):
        """Look up a user by email address."""
        return self.user_repo.get_by_attribute("email", email)

    def get_place(self, place_id):
        """Find a place by id."""
        return self.place_repo.get(place_id)

    def get_review(self, review_id):
        """Find a review by id."""
        return self.review_repo.get(review_id)

    def get_amenity(self, amenity_id):
        """Find an amenity by id."""
        return self.amenity_repo.get(amenity_id)
