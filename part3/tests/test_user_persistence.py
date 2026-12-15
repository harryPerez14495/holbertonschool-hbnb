"""Exercise the complete HTTP stack against a disposable SQLite file."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from uuid import UUID

from bcrypt import checkpw
from sqlalchemy import inspect

from app import create_app, db
from app.models import BaseModel, User
from app.persistence.user_repository import UserRepository

USERS = "/api/v1/users/"
LOGIN = "/api/v1/auth/login"
PLACES = "/api/v1/places/"
REVIEWS = "/api/v1/reviews/"


class UserPersistenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "accounts.db"
        self.boot()
        self.credentials = dict(email="admin@example.org", password="fixture")
        with self.app.app_context():
            self.admin_id = self.service.create_user(dict(
                self.credentials, first_name="Local", last_name="Admin",
                is_admin=True)).id
        self.admin = self.login(self.credentials)
        self.data = dict(first_name="Ana", last_name="Diaz",
                         email="ana@example.org", password="test-pw")
        self.uid = self.create(self.data)
        self.url = USERS + self.uid

    def boot(self):
        self.app = create_app(dict(TESTING=True, BCRYPT_LOG_ROUNDS=4,
                                   SQLALCHEMY_DATABASE_URI="sqlite:///" + str(self.path)))
        self.service = self.app.extensions["hbnb_facade"]
        self.public = self.app.test_client()
        with self.app.app_context():
            self.addCleanup(db.engine.dispose)

    def restart(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.boot()

    def login(self, data):
        client = self.app.test_client()
        credentials = {key: data[key] for key in ("email", "password")}
        response = client.post(LOGIN, json=credentials)
        self.assertEqual(response.status_code, 200)
        token = response.json["access_token"]
        client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + token
        return client

    def create(self, data):
        result = self.admin.post(USERS, json=data)
        self.assertEqual(result.status_code, 201)
        self.assertNotIn("password", result.json)
        return result.json["id"]

    def test_mapping(self):
        self.assertTrue(issubclass(BaseModel, db.Model))
        self.assertIsInstance(self.service.user_repo, UserRepository)
        self.assertEqual(UUID(self.uid).version, 4)
        with self.app.app_context():
            schema = inspect(db.engine)
            self.assertEqual(schema.get_table_names(), ["users"])
            columns = {c["name"] for c in schema.get_columns("users")}
            self.assertEqual(columns, {"id", "created_at", "updated_at", "email",
                                       "password", "first_name", "last_name", "is_admin"})
            self.assertEqual(schema.get_pk_constraint("users")["constrained_columns"],
                             ["id"])

    def test_stored_hash(self):
        connection = sqlite3.connect(self.path)
        self.addCleanup(connection.close)
        row = connection.execute("SELECT password, is_admin FROM users WHERE id=?",
                                 (self.uid,)).fetchone()
        self.assertTrue(checkpw(self.data["password"].encode(), row[0].encode()))
        self.assertEqual(row[1], 0)
        for url in (USERS, self.url):
            body = self.public.get(url).data
            self.assertNotIn(row[0].encode(), body)
            self.assertNotIn(b"password", body)

    def test_login_after_restart(self):
        self.restart()
        self.assertEqual(self.public.get(self.url).json["email"], self.data["email"])
        self.assertEqual(self.login(self.data).get("/api/v1/auth/protected").json["user_id"],
                         self.uid)
        self.admin = self.login(self.credentials)
        self.create(dict(self.data, email="second@example.org"))

    def test_update_survives_restart(self):
        with self.app.app_context():
            before = self.service.get_user(self.uid).created_at
        changes = dict(email=" NEW@example.org ", password="new-password", first_name="Eva")
        self.assertEqual(self.admin.put(self.url, json=changes).status_code, 200)
        self.restart()
        self.login(changes)
        denied = self.public.post(LOGIN, json=dict(email="new@example.org", password="test-pw"))
        self.assertEqual(denied.status_code, 401)
        with self.app.app_context():
            user = self.service.user_repo.get_user_by_email("NEW@example.org")
            self.assertEqual(user.first_name, "Eva")
            self.assertEqual(user.created_at, before)
            self.assertGreater(user.updated_at, before)

    def test_unique_constraint_rollback(self):
        with self.app.app_context():
            repo = self.service.user_repo
            with self.assertRaises(ValueError):
                repo.add(User(**dict(self.data, email=" ANA@EXAMPLE.ORG ")))
            self.assertEqual(len(repo.get_all()), 2)
            repo.update(self.uid, {"first_name": "Eva"})
            db.session.remove()
            self.assertEqual(repo.get(self.uid).first_name, "Eva")

    def test_delete_and_revoke(self):
        guest = self.login(self.data)
        self.assertEqual(self.public.delete(self.url).status_code, 401)
        self.assertEqual(guest.delete(self.url).status_code, 403)
        self.assertEqual(self.admin.delete(USERS + self.admin_id).status_code, 409)
        self.assertEqual(self.admin.delete(self.url).status_code, 200)
        self.assertEqual(guest.get("/api/v1/auth/protected").status_code, 401)
        self.assertEqual(self.admin.delete(self.url).status_code, 404)
        self.restart()
        self.assertEqual(self.public.get(self.url).status_code, 404)

    def test_links_across_requests(self):
        host = self.login(self.data)
        place = host.post(PLACES, json=dict(title="Casa", latitude=18,
                                            longitude=-66, price=50)).json
        self.assertEqual(self.admin.delete(self.url).status_code, 409)
        host.put(self.url, json={"first_name": "Eva"})
        url = PLACES + place["id"]
        self.assertEqual(self.public.get(url).json["owner"]["first_name"], "Eva")
        data = dict(self.data, email="guest@example.org")
        guest_id = self.create(data)
        review = self.login(data).post(REVIEWS, json=dict(
            place_id=place["id"], text="Great", rating=5))
        self.assertEqual(review.status_code, 201)
        self.assertEqual(self.admin.delete(USERS + guest_id).status_code, 409)
        self.assertEqual(host.delete(url).status_code, 200)
        self.assertEqual(self.admin.delete(USERS + guest_id).status_code, 200)
        self.assertEqual(self.admin.delete(self.url).status_code, 200)
