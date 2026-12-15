"""Check administrator permissions through real HTTP logins."""
import unittest

from app import create_app, db
from tests.session import admin_client

USERS = "/api/v1/users/"
PLACES = "/api/v1/places/"
REVIEWS = "/api/v1/reviews/"
AMENITIES = "/api/v1/amenities/"
LOGIN = "/api/v1/auth/login"


class AdminTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        ctx = self.app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.service = self.app.extensions["hbnb_facade"]
        self.public = self.app.test_client()
        self.admin = admin_client(self.app)
        self.profile = dict(first_name="Ana", last_name="Diaz",
                            email="ana@example.org", password="fixture")
        self.uid, self.host = self.account(self.profile)
        self.url = USERS + self.uid
        self.other = dict(self.profile, email="guest@example.org")

    def account(self, profile):
        result = self.admin.post(USERS, json=profile)
        self.assertEqual(result.status_code, 201)
        client = self.app.test_client()
        login = client.post(LOGIN, json={k: profile[k] for k in ("email", "password")})
        self.assertEqual(login.status_code, 200)
        client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + login.json["access_token"]
        return result.json["id"], client

    def test_registration_requires_admin(self):
        for client, status in ((self.public, 401), (self.host, 403)):
            self.assertEqual(client.post(USERS, json=self.other).status_code, status)
        self.assertIsNone(self.service.get_user_by_email(self.other["email"]))
        self.assertFalse(self.service.get_user(self.uid).is_admin)

    def test_admin_changes_credentials(self):
        data = dict(first_name="Eva", email="NEW@EXAMPLE.ORG", password="changed")
        result = self.admin.put(self.url, json=data)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["first_name"], "Eva")
        self.assertEqual(result.json["email"], "new@example.org")
        user = self.service.get_user(self.uid)
        self.assertTrue(user.verify_password("changed"))
        self.assertNotIn(user.password, result.get_data(as_text=True))
        self.assertNotIn("password", result.json)
        for password, status in (("fixture", 401), ("changed", 200)):
            login = self.public.post(LOGIN, json=dict(email=user.email, password=password))
            self.assertEqual(login.status_code, status)

    def test_duplicate_email(self):
        self.account(self.other)
        duplicate = dict(self.other, email=" GUEST@EXAMPLE.ORG ")
        self.assertEqual(self.admin.post(USERS, json=duplicate).status_code, 400)
        self.assertEqual(self.admin.put(self.url, json=duplicate).status_code, 400)
        self.assertEqual(self.service.get_user(self.uid).email, self.profile["email"])
        self.assertEqual(self.admin.put(self.url, json=self.profile).status_code, 200)

    def test_invalid_updates_are_atomic(self):
        user = self.service.get_user(self.uid)
        original = (user.first_name, user.email, user.password, user.updated_at)
        for patch in (dict(first_name="Eva", password="é" * 37),
                      dict(email="invalid", password="other"),
                      dict(first_name="x" * 51, password="other"),
                      dict(is_admin=True), dict(id="other")):
            self.assertEqual(self.admin.put(self.url, json=patch).status_code, 400)
            self.assertEqual(original, (user.first_name, user.email,
                                        user.password, user.updated_at))

    def test_amenities_require_admin(self):
        data = dict(name="Wifi")
        self.assertEqual(self.host.post(AMENITIES, json=data).status_code, 403)
        result = self.admin.post(AMENITIES, json=data)
        self.assertEqual(result.status_code, 201)
        url = AMENITIES + result.json["id"]
        self.assertEqual(self.host.put(url, json=dict(name="Pool")).status_code, 403)
        self.assertEqual(self.public.get(url).json["name"], "Wifi")
        self.assertEqual(self.admin.put(url, json=dict(name="Pool")).status_code, 200)
        self.assertEqual(self.public.get(url).json["name"], "Pool")

    def test_moderate_other_accounts_resources(self):
        author, guest = self.account(self.other)
        place = self.host.post(PLACES, json=dict(
            title="Casa", price=90, latitude=18, longitude=-66)).json
        url = PLACES + place["id"]
        review = guest.post(REVIEWS, json=dict(
            place_id=place["id"], rating=5, text="Great")).json
        link = REVIEWS + review["id"]
        self.assertEqual(self.admin.put(url, json={"price": 80}).status_code, 200)
        self.assertEqual(self.public.get(url).json["owner_id"], self.uid)
        self.assertEqual(self.admin.put(link, json={"rating": 4}).status_code, 200)
        self.assertEqual(self.public.get(link).json["user_id"], author)
        self.assertEqual(self.admin.delete(link).status_code, 200)
        self.assertEqual(self.public.get(link).status_code, 404)
        self.assertEqual(self.admin.delete(url).status_code, 200)
        self.assertEqual(self.public.get(url).status_code, 404)

    def test_demoted_admin_cannot_use_old_token(self):
        self.service.get_user_by_email("fixture-admin@example.org").is_admin = False
        db.session.commit()
        self.assertEqual(self.admin.post(USERS, json=self.other).status_code, 403)
        self.assertEqual(self.admin.put(self.url, json={"email": "a@b.org"}).status_code, 403)

    def test_promotion_requires_new_login(self):
        self.service.get_user(self.uid).is_admin = True
        db.session.commit()
        self.assertEqual(self.host.post(USERS, json=self.other).status_code, 403)
