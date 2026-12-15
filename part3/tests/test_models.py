"""Exercise model invariants and integration with the Task 0 repository."""
import unittest
from uuid import UUID

from app import create_app
from app.models import Amenity, BaseModel, Place, Review, User
from app.services.facade import HBnBFacade
from app.persistence.repository import InMemoryRepository


class ModelTests(unittest.TestCase):
    def setUp(self):
        context = create_app("testing").app_context()
        context.push()
        self.addCleanup(context.pop)
        self.owner = User("Ana", "Díaz", "Ana@example.org", password="test-only")
        self.guest = User("Luis", "Cruz", "luis@example.org", password="test-only")
        self.place = Place("Casa", "Ponce", 85, 18.01, -66.61, self.owner)

    def test_identity(self):
        obj = BaseModel()
        self.assertEqual(UUID(obj.id).version, 4)
        self.assertNotEqual(obj.id, self.owner.id)
        self.assertEqual(obj.created_at, obj.updated_at)
        with self.assertRaises(AttributeError):
            obj.id = "new"

    def test_timestamps(self):
        old = self.owner.created_at
        self.owner.update({"first_name": "Eva"})
        self.assertEqual(self.owner.created_at, old)
        self.assertGreaterEqual(self.owner.updated_at, old)
        self.assertEqual(self.owner.first_name, "Eva")

    def test_profile(self):
        self.assertFalse(self.owner.is_admin)
        self.assertEqual(self.owner.email, "ana@example.org")
        for key, bad in (("first_name", ""), ("last_name", "a" * 51),
                         ("is_admin", 1), ("email", "ana@"),
                         ("email", "a@b..com"), ("email", None)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                setattr(self.owner, key, bad)

    def test_email_uniqueness(self):
        service = HBnBFacade(user_repo=InMemoryRepository())
        data = dict(first_name="Ana", last_name="Díaz", email=self.owner.email,
                    password="test-only")
        user = service.create_user(data)
        with self.assertRaises(ValueError):
            service.create_user(dict(data, email=" ANA@EXAMPLE.ORG "))
        service.user_repo.add(self.guest)
        with self.assertRaises(ValueError):
            service.update_user(user.id, {"email": self.guest.email})
        self.assertEqual(user.email, data["email"])
        service.update_user(user.id, {"email": "new@example.org"})
        self.assertIs(service.get_user_by_email("NEW@example.org"), user)

    def test_owner(self):
        self.assertEqual(self.owner.places, [self.place])
        self.assertEqual(self.place.owner_id, self.owner.id)
        with self.assertRaises(ValueError):
            Place("X", "", 1, 0, 0, "no owner")

    def test_invalid_listing(self):
        for key, value in (("title", " "), ("title", "x" * 101),
                           ("price", 0), ("price", -1), ("price", True),
                           ("price", float("nan")), ("price", float("inf")),
                           ("latitude", 90.1), ("longitude", -181),
                           ("description", 123)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.place.update({key: value})

    def test_boundaries(self):
        for lat, lon in [(90, -180), (-90, 180)]:
            self.place.update({"latitude": lat, "longitude": lon})
            self.assertEqual((self.place.latitude, self.place.longitude),
                             (lat, lon))

    def test_atomic_update(self):
        old = self.place.updated_at
        with self.assertRaises(ValueError):
            self.place.update({"title": "Changed", "price": -1})
        self.assertEqual(self.place.title, "Casa")
        self.assertEqual(self.place.updated_at, old)

    def test_protected_fields(self):
        for key in ("id", "owner", "created_at", "_owner", "save", "unknown"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.place.update({key: None})

    def test_amenity_name(self):
        for value in ("", None, "x" * 51):
            with self.assertRaises(ValueError):
                Amenity(value)

    def test_shared_amenity(self):
        other = Place("B", None, 10, 0, 0, self.owner)
        wifi = Amenity("Wi-Fi")
        for place in (self.place, other, other):
            place.add_amenity(wifi)
        self.assertEqual(wifi.places, [self.place, other])
        self.assertEqual(other.amenities, [wifi])
        self.place.remove_amenity(wifi)
        self.assertEqual(wifi.places, [other])
        self.assertEqual(self.place.amenities, [])

    def test_review_links(self):
        review = Review("Great", 5, self.place, self.guest)
        self.place.add_review(review)
        self.assertEqual(self.place.reviews, [review])
        self.assertEqual(self.guest.reviews, [review])
        self.assertEqual(review.user_id, self.guest.id)
        self.assertEqual(review.place_id, self.place.id)
        review.update({"rating": 1})
        self.assertEqual(review.rating, 1)
        self.place.remove_review(review)
        self.assertEqual(self.guest.reviews, [])
        self.assertEqual(self.place.reviews, [])

    def test_invalid_review(self):
        for rating in (0, 6, True, 2.5, "3"):
            with self.assertRaises(ValueError):
                Review("Test", rating, self.place, self.guest)
        with self.assertRaises(ValueError):
            Review(" ", 4, self.place, self.guest)
        self.assertEqual(self.place.reviews, [])
        self.assertEqual(self.guest.reviews, [])

    def test_invalid_relationships(self):
        with self.assertRaises(ValueError):
            self.place.add_amenity("Wi-Fi")
        with self.assertRaises(ValueError):
            Review("X", 4, self.place, None)
        other = Place("B", None, 10, 0, 0, self.owner)
        with self.assertRaises(ValueError):
            other.add_review(Review("X", 4, self.place, self.guest))

    def test_repository_integration(self):
        repo = HBnBFacade().place_repo
        repo.add(self.place)
        repo.update(self.place.id, {"price": 95})
        self.assertEqual(repo.get(self.place.id).price, 95)
        with self.assertRaises(ValueError):
            repo.update(self.place.id, {"latitude": -95})
        self.assertEqual(self.place.latitude, 18.01)
