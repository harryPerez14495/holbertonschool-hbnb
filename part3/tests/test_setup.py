"""Check application wiring and persistence without a database."""
import unittest
from types import SimpleNamespace

from app import create_app
from app.persistence.repository import InMemoryRepository
from app.services import facade


class Record(SimpleNamespace):
    """Stand in for a domain model during setup tests."""

    def update(self, data):
        self.__dict__.update(data)


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryRepository()
        self.user = Record(id="1", email="a@example.org")
        self.repo.add(self.user)

    def test_read(self):
        self.assertIs(self.repo.get("1"), self.user)
        self.assertEqual(self.repo.get_all(), [self.user])

    def test_update(self):
        self.repo.update("1", {"email": "b@example.org"})
        self.assertEqual(self.repo.get("1").email, "b@example.org")

    def test_delete(self):
        self.repo.delete("1")
        self.repo.delete("1")
        self.assertIsNone(self.repo.get("1"))
        self.assertEqual(self.repo.get_all(), [])

    def test_attribute(self):
        self.assertIs(self.repo.get_by_attribute("email", self.user.email),
                      self.user)
        self.assertIsNone(self.repo.get_by_attribute("absent", None))

    def test_invalid_id(self):
        for obj in (Record(), Record(id=""), self.user):
            with self.assertRaises(ValueError):
                self.repo.add(obj)

    def test_protect_id(self):
        with self.assertRaises(ValueError):
            self.repo.update("1", {"id": "2"})

    def test_isolation(self):
        with create_app({"TESTING": True, "USER_REPOSITORY": "memory"}).app_context():
            facade.user_repo.add(self.user)
            self.assertIs(facade.get_user_by_email(self.user.email), self.user)
            self.assertIs(facade.get_user("1"), self.user)
            self.assertIsNone(facade.get_place("1"))
            self.assertIsNone(facade.get_review("1"))
            self.assertIsNone(facade.get_amenity("1"))
        with create_app({"TESTING": True, "USER_REPOSITORY": "memory"}).app_context():
            self.assertIsNone(facade.get_user("1"))

    def test_swagger(self):
        client = create_app("testing").test_client()
        self.assertEqual(client.get("/api/v1/").status_code, 200)
        response = client.get("/swagger.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["info"]["title"], "HBnB API")
