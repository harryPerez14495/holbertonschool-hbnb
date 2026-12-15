"""Exercise the HTTP contract for Task 2 using isolated Flask apps."""
import unittest
from tests.session import sign_in, admin_client

from bcrypt import checkpw

from app import create_app

URL = "/api/v1/users/"
DATA = dict(first_name="Ana", last_name="Díaz", email="ana@example.org")


class UserApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        ctx = self.app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.client = self.app.test_client()
        self.admin = admin_client(self.app)
        self.initial = self.client.get(URL).json

    def register(self, **extra):
        extra.setdefault("password", "example-test-only")
        response = self.admin.post(URL, json=dict(DATA, **extra))
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.json), set(DATA) | {"id"})
        sign_in(self.client, response.json["id"])
        return response.json

    def test_empty(self):
        self.client = create_app("testing").test_client()
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, [])

    def test_get_by_id(self):
        user = self.register()
        response = self.client.get(URL + user["id"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, dict(DATA, id=user["id"]))

    def test_list(self):
        a = self.register()
        b = self.register(email="b@example.org")
        self.assertCountEqual(self.client.get(URL).json, self.initial + [a, b])

    def test_update(self):
        url = URL + self.register()["id"]
        response = self.client.put(url, json={"first_name": "Eva"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["first_name"], "Eva")
        self.assertEqual(response.json["last_name"], DATA["last_name"])
        self.assertEqual(self.client.get(url).json, response.json)

    def test_reject_email_change(self):
        url = URL + self.register()["id"]
        result = self.client.put(url, json={"email": "OTHER@example.org"})
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.client.get(url).json["email"], DATA["email"])

    def test_duplicate(self):
        self.register()
        result = self.admin.post(URL, json=dict(
            DATA, email=" ANA@EXAMPLE.ORG ", password="test-only"))
        self.assertEqual(result.status_code, 400)
        self.assertEqual(len(self.client.get(URL).json), 2)

    def test_conflict(self):
        first = self.register()
        other = self.register(email="other@example.org")
        url = URL + other["id"]
        result = self.client.put(url, json={"email": first["email"]})
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.client.get(url).json, other)

    def test_password(self):
        value = "distinct-test-string"
        user = self.register(password=value)
        url = URL + user["id"]
        stored = self.app.extensions["hbnb_facade"].get_user(user["id"])
        self.assertTrue(checkpw(value.encode(), stored.password.encode()))
        self.assertNotIn(value, vars(stored).values())
        for response in (self.client.get(URL), self.client.get(url),
                         self.client.put(url, json={"last_name": "Paz"})):
            self.assertNotIn(b"password", response.data)
            self.assertNotIn(value.encode(), response.data)
            self.assertNotIn(stored._password_hash.encode(), response.data)

    def test_invalid_registration(self):
        for data in ([], {}, {"email": "x"}, dict(DATA, first_name=" "),
                     dict(DATA, email="bad"), dict(DATA, last_name=9),
                     dict(DATA, password=None), dict(DATA, is_admin=True)):
            with self.subTest(data=data):
                if isinstance(data, dict) and data:
                    data.setdefault("password", "test-only")
                self.assertEqual(self.admin.post(URL, json=data).status_code, 400)
        self.assertEqual(self.client.get(URL).json, self.initial)

    def test_malformed_json(self):
        result = self.admin.post(URL, data="{", content_type="application/json")
        self.assertEqual(result.status_code, 400)
        self.assertIn("error", result.json)

    def test_invalid_update(self):
        user = self.register()
        url = URL + user["id"]
        for data in ({}, {"id": "x"}, {"is_admin": "yes"}, {"password": "x"},
                     {"first_name": "Test", "email": "bad"}):
            self.assertEqual(self.client.put(url, json=data).status_code, 400)
            self.assertEqual(self.client.get(url).json, user)

    def test_missing(self):
        self.register()
        url = URL + "missing"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.put(url, json=DATA).status_code, 404)

    def test_regular_user_cannot_delete(self):
        user = self.register()
        url = URL + user["id"]
        self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertEqual(self.client.get(url).json, user)

    def test_docs(self):
        spec = self.client.get("/swagger.json").json
        self.assertIn("post", spec["paths"][URL])
        item = spec["paths"][URL + "{user_id}"]
        self.assertIn("put", item)
        self.assertIn("get", item)
        self.assertIn("delete", item)
        self.assertIn("403", item["delete"]["responses"])
        self.assertNotIn("password", spec["definitions"]["User"]["properties"])
