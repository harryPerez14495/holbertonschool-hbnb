"""Test bcrypt storage, validation and public response boundaries."""
import unittest
from tests.session import sign_in, admin_client

from bcrypt import checkpw

from app import create_app
from app.models.user import User

URL = "/api/v1/users/"
PROFILE = dict(first_name="Ana", last_name="Díaz", email="ana@example.org")
SAMPLE = "  Sample-only-ñ  "


class PasswordTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        self.admin = admin_client(self.client.application)
        self.service = self.app.extensions["hbnb_facade"]
        ctx = self.app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)

    def register(self, password=SAMPLE):
        response = self.admin.post(URL, json=dict(PROFILE, password=password))
        self.assertEqual(response.status_code, 201, response.data)
        return self.service.get_user(response.json["id"])

    def test_registration_requires_password(self):
        self.assertEqual(self.admin.post(URL, json=PROFILE).status_code, 400)
        with self.assertRaises(ValueError):
            self.service.create_user(PROFILE)
        self.assertEqual([u for u in self.service.get_all_users() if not u.is_admin], [])

    def test_invalid_passwords(self):
        for value in (None, False, 12, [], {}, "", "  ", "x" * 73, "é" * 37):
            with self.subTest(kind=type(value).__name__):
                res = self.admin.post(URL, json=dict(PROFILE, password=value))
                self.assertEqual(res.status_code, 400)
        self.assertEqual([u for u in self.service.get_all_users() if not u.is_admin], [])

    def test_byte_boundary(self):
        user = self.register("é" * 36)
        self.assertTrue(user.verify_password("é" * 36))
        self.assertFalse(user.verify_password("é" * 36 + "x"))

    def test_model_stores_bcrypt(self):
        user = self.register()
        self.assertTrue(user.password.startswith("$2b$"))
        self.assertTrue(checkpw(SAMPLE.encode(), user.password.encode()))
        self.assertNotIn(SAMPLE, vars(user).values())

    def test_password_verification(self):
        user = self.register()
        self.assertTrue(user.verify_password(SAMPLE))
        for bad in (SAMPLE.strip(), "wrong", None, "", 123):
            self.assertFalse(user.verify_password(bad))

    def test_random_salts(self):
        one = self.register()
        two = User("Luz", "Paz", "luz@example.org", SAMPLE)
        self.assertNotEqual(one.password, two.password)
        self.assertTrue(two.verify_password(SAMPLE))

    def test_rehash(self):
        user = self.register()
        user.hash_password("changed-test-password")
        self.assertFalse(user.verify_password(SAMPLE))
        self.assertTrue(user.verify_password("changed-test-password"))

    def test_failed_change_preserves_hash(self):
        user = self.register()
        old = user.password
        with self.assertRaises(ValueError):
            user.hash_password("")
        with self.assertRaises(AttributeError):
            user.password = SAMPLE
        with self.assertRaises(ValueError):
            user.update({"password": "plaintext"})
        self.assertEqual(user.password, old)

    def test_public_responses(self):
        user = self.register()
        sign_in(self.client, user.id)
        place = self.client.post("/api/v1/places/", json=dict(
            title="Casa", price=100, owner_id=user.id, latitude=18, longitude=-66))
        self.assertEqual(place.status_code, 201)
        for url in (URL, URL + user.id, "/api/v1/places/",
                    "/api/v1/places/" + place.json["id"]):
            result = self.client.get(url)
            self.assertEqual(result.status_code, 200)
            self.assertNotIn(b"password", result.data)
            self.assertNotIn(user.password.encode(), result.data)
            self.assertNotIn(SAMPLE.strip(), str(result.json))

    def test_duplicate_no_leak(self):
        user = self.register()
        res = self.admin.post(URL, json=dict(PROFILE, password=SAMPLE))
        self.assertEqual(res.status_code, 400)
        self.assertNotIn(SAMPLE.strip(), str(res.json))
        self.assertNotIn(user.password, str(res.json))

    def test_swagger_fields(self):
        models = self.client.get("/swagger.json").json["definitions"]
        self.assertIn("password", models["UserRegistration"]["required"])
        for model in ("User", "PlaceOwner"):
            self.assertNotIn("password", models[model]["properties"])

    def test_normal_cost_isolated_from_test_app(self):
        real = create_app("production")
        create_app("testing")
        with real.app_context():
            user = User(**PROFILE, password=SAMPLE)
            self.assertEqual(user.password.split("$")[2], "12")
            self.assertTrue(user.verify_password(SAMPLE))
