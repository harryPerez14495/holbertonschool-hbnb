"""Exercise real registration, login and ownership across HTTP requests."""
import unittest
from concurrent.futures import ThreadPoolExecutor

from app import create_app
from tests.session import admin_client

USERS = "/api/v1/users/"
PLACES = "/api/v1/places/"
REVIEWS = "/api/v1/reviews/"
AMENITIES = "/api/v1/amenities/"


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        ctx = self.app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.service = self.app.extensions["hbnb_facade"]
        self.public = self.app.test_client()
        self.admin = admin_client(self.app)
        self.owner, self.host = self.account("Ana")
        self.author, self.guest = self.account("Luis")
        self.feature = self.admin.post(AMENITIES, json={"name": "Wifi"}).json["id"]
        self.listing = dict(title="Villa", price=80, latitude=18, longitude=-66,
                            amenities=[self.feature])
        result = self.host.post(PLACES, json=self.listing)
        self.assertEqual(result.status_code, 201)
        self.pid = result.json["id"]
        self.place = PLACES + self.pid
        self.body = dict(text="Great", rating=5, place_id=self.pid)

    def account(self, name):
        credentials = dict(email=name.lower() + "@example.org", password="fixture")
        profile = dict(credentials, first_name=name, last_name="Diaz")
        user = self.admin.post(USERS, json=profile)
        self.assertEqual(user.status_code, 201)
        response = self.public.post("/api/v1/auth/login", json=credentials)
        self.assertEqual(response.status_code, 200)
        client = self.app.test_client()
        client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + response.json["access_token"]
        return user.json["id"], client

    def review(self):
        response = self.guest.post(REVIEWS, json=self.body)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["user_id"], self.author)
        return REVIEWS + response.json["id"]

    def test_public_reads(self):
        url = self.review()
        for path in (USERS, USERS + self.owner, AMENITIES, AMENITIES + self.feature,
                     PLACES, self.place, self.place + "/reviews", REVIEWS, url):
            with self.subTest(path=path):
                self.assertEqual(self.public.get(path).status_code, 200)

    def test_every_protected_write(self):
        url = self.review()
        for method, path in (("POST", PLACES), ("PUT", self.place),
                             ("DELETE", self.place), ("PUT", USERS + self.owner),
                             ("POST", REVIEWS), ("PUT", url), ("DELETE", url),
                             ("POST", AMENITIES), ("PUT", AMENITIES + self.feature)):
            with self.subTest(method=method, path=path):
                result = self.public.open(path, method=method, json={})
                self.assertEqual(result.status_code, 401)

    def test_invalid_token_write(self):
        result = self.public.post(PLACES, json=self.listing,
                                  headers={"Authorization": "Bearer malformed"})
        self.assertEqual(result.status_code, 401)
        self.assertEqual(len(self.public.get(PLACES).json), 1)

    def test_owner_from_token(self):
        self.assertEqual(self.public.get(self.place).json["owner"]["id"], self.owner)
        result = self.guest.post(PLACES, json=dict(self.listing, owner_id=self.owner))
        self.assertEqual(result.status_code, 400)
        self.assertEqual(len(self.public.get(PLACES).json), 1)

    def test_foreign_place(self):
        self.assertEqual(self.guest.put(self.place, json={"price": 1}).status_code, 403)
        self.assertEqual(self.guest.delete(self.place).status_code, 403)
        self.assertEqual(self.public.get(self.place).json["price"], 80)
        self.assertEqual(self.host.put(self.place, json={"price": 90}).status_code, 200)

    def test_foreign_profile(self):
        url = USERS + self.owner
        result = self.guest.put(url, json={"first_name": "Changed"})
        self.assertEqual(result.status_code, 403)
        self.assertEqual(self.public.get(url).json["first_name"], "Ana")

    def test_sensitive_profile_fields(self):
        url = USERS + self.owner
        before = self.public.get(url).json
        for key, value in (("email", "new@example.org"), ("password", "new"),
                           ("id", self.author), ("is_admin", True)):
            result = self.host.put(url, json={"first_name": "Changed", key: value})
            self.assertEqual(result.status_code, 400)
            self.assertEqual(self.public.get(url).json, before)

    def test_own_place_review(self):
        self.assertEqual(self.host.post(REVIEWS, json=self.body).status_code, 400)
        self.assertEqual(self.public.get(REVIEWS).json, [])

    def test_spoofed_author(self):
        result = self.host.post(REVIEWS, json=dict(self.body, user_id=self.author))
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.public.get(REVIEWS).json, [])

    def test_duplicate_review(self):
        url = self.review()
        result = self.guest.post(REVIEWS, json=dict(self.body, rating=2))
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.public.get(self.place + "/reviews").json,
                         [self.public.get(url).json])

    def test_concurrent_duplicate(self):
        def submit(_):
            client = self.app.test_client()
            header = self.guest.environ_base["HTTP_AUTHORIZATION"]
            return client.post(REVIEWS, json=self.body,
                               headers={"Authorization": header}).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(submit, range(2))), [201, 400])
        self.assertEqual(len(self.public.get(REVIEWS).json), 1)

    def test_only_author_can_edit_or_delete(self):
        url = self.review()
        self.assertEqual(self.host.put(url, json={"rating": 2}).status_code, 403)
        self.assertEqual(self.host.delete(url).status_code, 403)
        self.assertEqual(self.public.get(url).json["rating"], 5)
        self.assertEqual(self.guest.put(url, json={"rating": 3}).status_code, 200)
        self.assertEqual(self.guest.delete(url).status_code, 200)
        self.assertEqual(self.public.get(url).status_code, 404)

    def test_delete_place_cleans_links(self):
        url = self.review()
        self.assertEqual(self.host.delete(self.place).status_code, 200)
        for path in (self.place, self.place + "/reviews", url):
            self.assertEqual(self.public.get(path).status_code, 404)
        self.assertEqual(self.service.get_user(self.owner).places, [])
        self.assertEqual(self.service.get_user(self.author).reviews, [])
        self.assertEqual(self.service.get_amenity(self.feature).places, [])
        self.assertEqual(self.host.delete(self.place).status_code, 404)

    def test_swagger_permissions(self):
        spec = self.public.get("/swagger.json").json
        for url, methods in ((USERS, ["post"]), (PLACES, ["post"]), (REVIEWS, ["post"]),
                             (USERS + "{user_id}", ["put"]),
                             (PLACES + "{place_id}", ["put", "delete"]),
                             (REVIEWS + "{review_id}", ["put", "delete"]),
                             (AMENITIES, ["post"]), (AMENITIES + "{amenity_id}", ["put"])):
            path = spec["paths"][url]
            self.assertFalse(path["get"].get("security"))
            for method in methods:
                self.assertEqual(path[method]["security"], [{"Bearer": []}])
                self.assertIn("401", path[method]["responses"])
        for model, key in (("PlaceCreate", "owner_id"),
                           ("ReviewCreate", "user_id")):
            self.assertNotIn(key, spec["definitions"][model]["properties"])
