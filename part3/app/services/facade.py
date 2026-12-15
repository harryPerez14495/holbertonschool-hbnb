"""Coordinate access to the four HBnB repositories."""
from threading import RLock

from app.models.amenity import Amenity
from app.models.place import Place
from app.models.review import Review
from app.models.user import User, normalize_email
from app.persistence.repository import SQLAlchemyRepository
from app.persistence.user_repository import UserRepository


class HBnBFacade:
    """Provide a single service entry point for API resources."""

    def __init__(self, repository_factory=None, *, user_repo=None):
        self._users_lock = RLock()
        self._reviews_lock = RLock()
        self.user_repo = (UserRepository() if user_repo is None
                          else user_repo)
        self._user_links = {}

        def repository(model):
            if repository_factory is not None:
                return repository_factory()
            return SQLAlchemyRepository(model)

        self.place_repo = repository(Place)
        self.review_repo = repository(Review)
        self.amenity_repo = repository(Amenity)
        # Keep only the pre-existing Task 6 links alive between requests.
        # The database remains the source of all scalar fields.
        self._place_links = {}
        self._review_links = {}
        self._amenity_links = {}

    def _attach_links(self, user):
        """Share transient reverse links across separate ORM sessions."""
        if user is not None and isinstance(user, User):
            user._places, user._reviews = self._user_links.setdefault(
                user.id, (user._places, user._reviews))
        return user

    def get_all_users(self):
        """List users through the repository interface."""
        with self._users_lock:
            return [self._attach_links(u) for u in self.user_repo.get_all()]

    def get_user(self, user_id):
        """Find a user by id."""
        return self._attach_links(self.user_repo.get(user_id))

    def get_user_by_email(self, email):
        """Look up a user by email address."""
        if isinstance(self.user_repo, UserRepository):
            return self._attach_links(self.user_repo.get_user_by_email(email))
        email = normalize_email(email)
        return self._attach_links(self.user_repo.get_by_attribute("email", email))

    def create_user(self, user_data):
        """Register a user with a unique normalized email."""
        if not isinstance(user_data, dict) or "password" not in user_data:
            raise ValueError("Password is required")
        user = User(**user_data)
        with self._users_lock:
            if self.get_user_by_email(user.email) is not None:
                raise ValueError("Email already registered")
            self.user_repo.add(user)
            return self._attach_links(user)

    def update_user(self, user_id, user_data):
        """Reject email conflicts before changing the user."""
        with self._users_lock:
            user = self.get_user(user_id)
            if user is None:
                return None
            if not isinstance(user_data, dict):
                raise ValueError("Expected a dictionary")
            if "email" in user_data:
                other = self.get_user_by_email(user_data["email"])
                if other is not None and other.id != user_id:
                    raise ValueError("Email already registered")
            self.user_repo.update(user_id, user_data)
            return user

    def delete_user(self, user_id):
        """Prevent dangling references to accounts in the memory stores."""
        with self._users_lock, self._reviews_lock:
            user = self.get_user(user_id)
            if user is None:
                return False
            if user.places or user.reviews:
                raise ValueError("Account has places or reviews")
            self.user_repo.delete(user_id)
            self._user_links.pop(user_id, None)
            return True

    def _place(self, item):
        if item is not None:
            links = self._place_links.setdefault(
                item.id, (item.owner, item.owner_id, item._reviews, item._amenities))
            item._owner, item._owner_id, item._reviews, item._amenities = links
        return item

    def _review(self, item):
        if item is not None:
            links = self._review_links.setdefault(
                item.id, (item.place, item.user, item.user_id))
            item._place, item._user, item._user_id = links
        return item

    def _amenity(self, item):
        if item is not None:
            item._places = self._amenity_links.setdefault(item.id, item._places)
        return item

    def get_place(self, place_id):
        return self._place(self.place_repo.get(place_id))

    def get_review(self, review_id):
        return self._review(self.review_repo.get(review_id))

    def get_amenity(self, amenity_id):
        return self._amenity(self.amenity_repo.get(amenity_id))

    @staticmethod
    def _check_amenity_data(data):
        """Only the name can be supplied by clients."""
        if not isinstance(data, dict) or set(data) != {"name"}:
            raise ValueError("Expected a JSON object with only the name field")

    def create_amenity(self, amenity_data):
        """Validate and persist a new amenity."""
        self._check_amenity_data(amenity_data)
        amenity = Amenity(**amenity_data)
        self.amenity_repo.add(amenity)
        return self._amenity(amenity)

    def get_all_amenities(self):
        """Retrieve all amenities through the repository interface."""
        return [self._amenity(a) for a in self.amenity_repo.get_all()]

    def update_amenity(self, amenity_id, amenity_data):
        """Rename an existing amenity or return None for a missing id."""
        if self.get_amenity(amenity_id) is None:
            return None
        self._check_amenity_data(amenity_data)
        self.amenity_repo.update(amenity_id, amenity_data)
        return self.get_amenity(amenity_id)

    def delete_amenity(self, amenity_id):
        """Discard a feature and remove its temporary display links."""
        item = self.get_amenity(amenity_id)
        if item is None:
            return False
        self.amenity_repo.delete(amenity_id)
        for place in item.places:
            place._amenities.pop(amenity_id, None)
        item._places.clear()
        self._amenity_links.pop(amenity_id, None)
        return True

    def get_place_amenities(self, place):
        """Read current names, including edits from another request."""
        return [self.get_amenity(key) for key in place._amenities]

    def get_all_places(self):
        """List the stored places."""
        return [self._place(p) for p in self.place_repo.get_all()]

    def _place_fields(self, data, current=None):
        """Resolve all references before touching any object or reverse link."""
        if not isinstance(data, dict) or not data:
            raise ValueError("Expected a non-empty JSON object")
        required = {"title", "price", "latitude", "longitude", "owner_id"}
        if set(data) - required - {"description", "amenities"}:
            raise ValueError("Unsupported place field")
        if "description" in data and not isinstance(data["description"], str):
            raise ValueError("Description must be a string")
        if current is None and not required.issubset(data):
            missing = sorted(required.difference(data))
            raise ValueError("Missing fields: " + ", ".join(missing))
        fields = data.copy()
        if current is None:
            owner_id = fields.pop("owner_id")
            if not isinstance(owner_id, str) or not owner_id:
                raise ValueError("Invalid owner_id")
            owner = self.get_user(owner_id)
            if owner is None:
                raise ValueError("Owner not found")
            fields["owner"] = owner
        elif fields.pop("owner_id", current.owner_id) != current.owner_id:
            raise ValueError("Cannot change owner_id")

        if "amenities" not in fields:
            return fields, None
        ids = fields.pop("amenities")
        if not isinstance(ids, list):
            raise ValueError("Expected a list of amenity IDs")
        resolved = {}
        for key in ids:
            if not isinstance(key, str) or not key or key in resolved:
                raise ValueError("Expected distinct amenity IDs")
            item = self.get_amenity(key)
            if item is None:
                raise ValueError("Amenity not found")
            resolved[key] = item
        return fields, list(resolved.values())

    def create_place(self, place_data):
        """Create a listing after validating its owner and amenities."""
        with self._users_lock:
            if isinstance(place_data, dict) and "owner_id" not in place_data:
                if set(place_data) - set(Place._checks) or "title" not in place_data:
                    raise ValueError("Invalid scalar listing")
                fields, amenities = place_data, None
            else:
                fields, amenities = self._place_fields(place_data)
            place = Place(**fields)
            for amenity in amenities or []:
                place.add_amenity(amenity)
            try:
                self.place_repo.add(place)
            except Exception:
                if place.owner is not None:
                    place.owner._places.pop(place.id, None)
                for item in amenities or []:
                    item._places.pop(place.id, None)
                raise
            return self._place(place)

    def delete_place(self, place_id):
        """Remove a listing, its reviews and links to shared amenities."""
        with self._reviews_lock:
            place = self.get_place(place_id)
            if place is None:
                return False
            for key in list(place._reviews):
                self.delete_review(key)
            for amenity in place.amenities:
                place.remove_amenity(amenity)
            self.place_repo.delete(place_id)
            if place.owner is not None:
                place.owner._places.pop(place_id, None)
            self._place_links.pop(place_id, None)
            return True

    def update_place(self, place_id, place_data):
        """Serialize listing changes with review creation and deletion."""
        with self._reviews_lock:
            return self._update_place(place_id, place_data)

    def _update_place(self, place_id, place_data):
        """Apply validated fields and optionally replace the amenity list."""
        place = self.get_place(place_id)
        if place is None:
            return None
        fields, amenities = self._place_fields(place_data, place)
        if fields:
            self.place_repo.update(place_id, fields)
        if amenities is not None:
            for old in place.amenities:
                place.remove_amenity(old)
            for item in amenities:
                place.add_amenity(item)
        return place

    def get_all_reviews(self):
        """Return all stored reviews."""
        with self._reviews_lock:
            return [self._review(r) for r in self.review_repo.get_all()]

    def get_reviews_by_place(self, place_id):
        """Distinguish an unknown place from one with no reviews."""
        with self._reviews_lock:
            place = self.get_place(place_id)
            if place is None:
                return None
            return [self.get_review(key) for key in place._reviews]

    def create_review(self, review_data):
        """Validate both references before attaching a review."""
        if isinstance(review_data, dict) and set(review_data) == {"text", "rating"}:
            review = Review(**review_data)
            self.review_repo.add(review)
            return self._review(review)
        required = {"text", "rating", "place_id", "user_id"}
        if not isinstance(review_data, dict) or set(review_data) != required:
            raise ValueError("Expected text, rating, user_id and place_id")
        for key in ("user_id", "place_id"):
            value = review_data[key]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Invalid {key}")
        with self._users_lock, self._reviews_lock:
            user = self.get_user(review_data["user_id"])
            place = self.get_place(review_data["place_id"])
            if user is None or place is None:
                raise ValueError("Invalid user or place")
            if place.owner_id is None:
                raise ValueError("Owner unavailable for this listing")
            if place.owner_id == user.id:
                raise ValueError("You cannot review your own place")
            if any(item.user_id == user.id for item in place.reviews):
                raise ValueError("You have already reviewed this place")
            review = Review(text=review_data["text"], rating=review_data["rating"],
                            place=place, user=user)
            try:
                self.review_repo.add(review)
            except Exception:
                place.remove_review(review)
                raise
            return self._review(review)

    def update_review(self, review_id, review_data):
        """Validate all changes together without transferring ownership."""
        with self._reviews_lock:
            review = self.get_review(review_id)
            if review is None:
                return None
            if not isinstance(review_data, dict):
                raise ValueError("Expected a JSON object")
            data = review_data.copy()
            for key in ("place_id", "user_id"):
                if key in data and data.pop(key) != getattr(review, key):
                    raise ValueError(f"Cannot change {key}")
            if not data or set(data) - {"text", "rating"}:
                raise ValueError("Supply text or rating")
            self.review_repo.update(review_id, data)
            return self.get_review(review_id)

    def delete_review(self, review_id):
        """Remove one review from storage, its author and its place."""
        with self._reviews_lock:
            review = self.get_review(review_id)
            if review is None:
                return False
            self.review_repo.delete(review_id)
            if review.place is not None:
                review.place._reviews.pop(review_id, None)
                review.user._reviews.pop(review_id, None)
            self._review_links.pop(review_id, None)
            return True
