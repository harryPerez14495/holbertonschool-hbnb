"""Check JWT issuance, verification and API documentation."""
import unittest
from datetime import timedelta

from flask_jwt_extended import create_access_token, create_refresh_token, decode_token

from app import create_app
from tests.session import admin_client


class AuthTests(unittest.TestCase):
    login = "/api/v1/auth/login"
    protected = "/api/v1/auth/protected"

    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        self.data = dict(email="ana@example.org", password="fixture-password")
        result = admin_client(self.client.application).post("/api/v1/users/", json=dict(
            self.data, first_name="Ana", last_name="Diaz"))
        self.assertEqual(result.status_code, 201)
        self.uid = result.json["id"]

    def token(self):
        result = self.client.post(self.login, json=self.data)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["Cache-Control"], "no-store")
        self.assertEqual(set(result.json), {"access_token"})
        return result.json["access_token"]

    def access(self, token):
        return self.client.get(self.protected, headers={
            "Authorization": "Bearer " + token})

    def test_claims(self):
        with self.app.app_context():
            claims = decode_token(self.token())
        self.assertEqual(claims["sub"], self.uid)
        self.assertIs(claims["is_admin"], False)
        self.assertEqual(claims["exp"] - claims["iat"], 900)
        self.assertFalse({"email", "password", "password_hash"} & claims.keys())
        self.assertNotIn(self.data["password"], str(claims))

    def test_protected(self):
        result = self.access(self.token())
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["user_id"], self.uid)
        self.assertIs(result.json["is_admin"], False)

    def test_admin(self):
        with self.app.app_context():
            self.data["email"] = "admin@example.org"
            self.app.extensions["hbnb_facade"].create_user(dict(
                self.data, first_name="Admin", last_name="Test", is_admin=True))
        self.assertIs(self.access(self.token()).json["is_admin"], True)

    def test_role_injection(self):
        response = self.client.post(self.login, json=dict(self.data, is_admin=True))
        self.assertEqual(response.status_code, 400)

    def test_invalid_credentials(self):
        for change in (dict(email="other@example.org"), dict(password="wrong")):
            result = self.client.post(self.login, json={**self.data, **change})
            self.assertEqual(result.status_code, 401)
            self.assertEqual(result.json, {"error": "Invalid credentials"})

    def test_payload(self):
        for value in ([], {}, {"email": "a"}, dict(self.data, password=1),
                      dict(self.data, email=" "), dict(self.data, password=None)):
            self.assertEqual(self.client.post(self.login, json=value).status_code, 400)
        self.assertEqual(self.client.post(self.login, data="{",
                         content_type="application/json").status_code, 400)

    def test_missing(self):
        self.assertEqual(self.client.get(self.protected).status_code, 401)

    def test_malformed(self):
        self.assertEqual(self.access("not-a-token").status_code, 401)

    def test_tampered(self):
        head, body, signature = self.token().split(".")
        first = "A" if signature[0] != "A" else "B"
        altered = ".".join([head, body, first + signature[1:]])
        self.assertEqual(self.access(altered).status_code, 401)

    def test_expired(self):
        with self.app.app_context():
            token = create_access_token(self.uid, expires_delta=timedelta(seconds=-5))
        self.assertEqual(self.access(token).status_code, 401)

    def test_refresh_not_allowed(self):
        with self.app.app_context():
            token = create_refresh_token(self.uid)
        self.assertEqual(self.access(token).status_code, 401)

    def test_missing_user(self):
        with self.app.app_context():
            token = create_access_token("missing", additional_claims={"is_admin": False})
        self.assertEqual(self.access(token).status_code, 401)

    def test_short_key(self):
        with self.assertRaises(ValueError):
            create_app({"JWT_SECRET_KEY": "short"})

    def test_swagger(self):
        spec = self.client.get("/swagger.json").json
        self.assertIn("Bearer", spec["securityDefinitions"])
        self.assertIn("post", spec["paths"][self.login])
        self.assertEqual(spec["paths"][self.protected]["get"]["security"],
                         [{"Bearer": []}])
