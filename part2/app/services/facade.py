"""Coordinate access to the four HBnB repositories."""
from threading import RLock

from app.models.amenity import Amenity
from app.models.place import Place
from app.models.user import User, normalize_email
from app.persistence.repository import InMemoryRepository


class HBnBFacade:
    """Provide a single service entry point for API resources."""

    def __init__(self, repository_factory=InMemoryRepository):
        self._users_lock = RLock()
        self.user_repo = repository_factory()
        self.place_repo = repository_factory()
        self.review_repo = repository_factory()
        self.amenity_repo = repository_factory()

    def get_all_users(self):
        """List users through the repository interface."""
        with self._users_lock:
            return self.user_repo.get_all()

    def get_user(self, user_id):
        """Find a user by id."""
        return self.user_repo.get(user_id)

    def get_user_by_email(self, email):
        """Look up a user by email address."""
        return self.user_repo.get_by_attribute("email", normalize_email(email))

    def create_user(self, user_data):
        """Register a user with a unique normalized email."""
        user = User(**user_data)
        with self._users_lock:
            if self.get_user_by_email(user.email) is not None:
                raise ValueError("Email already registered")
            self.user_repo.add(user)
            return user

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

    def get_place(self, place_id):
        """Find a place by id."""
        return self.place_repo.get(place_id)

    def get_review(self, review_id):
        """Find a review by id."""
        return self.review_repo.get(review_id)

    def get_amenity(self, amenity_id):
        """Find an amenity by id."""
        return self.amenity_repo.get(amenity_id)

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
        return amenity

    def get_all_amenities(self):
        """Retrieve all amenities through the repository interface."""
        return self.amenity_repo.get_all()

    def update_amenity(self, amenity_id, amenity_data):
        """Rename an existing amenity or return None for a missing id."""
        if self.get_amenity(amenity_id) is None:
            return None
        self._check_amenity_data(amenity_data)
        self.amenity_repo.update(amenity_id, amenity_data)
        return self.get_amenity(amenity_id)

    def get_all_places(self):
        """List the stored places."""
        return self.place_repo.get_all()

    def _place_fields(self, data, current=None):
        """Resolve all references before touching any object or reverse link."""
        if not isinstance(data, dict) or not data:
            raise ValueError("Expected a non-empty JSON object")
        required = {"title", "price", "latitude", "longitude", "owner_id"}
        if set(data) - required - {"description", "amenities"}:
            raise ValueError("Unsupported place field")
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
        fields, amenities = self._place_fields(place_data)
        place = Place(**fields)
        for amenity in amenities or []:
            place.add_amenity(amenity)
        self.place_repo.add(place)
        return place

    def update_place(self, place_id, place_data):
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
