"""Check the review lifecycle through HTTP and verify stored links."""
import unittest
from tests.session import sign_in, admin_client
from uuid import UUID

from app import create_app

REV = "/api/v1/reviews/"
PLACES = "/api/v1/places/"
USERS = "/api/v1/users/"


class ReviewApiTests(unittest.TestCase):
    def setUp(self):
        app = create_app("testing")
        ctx = app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.client = app.test_client()
        self.admin = admin_client(self.client.application)
        self.service = app.extensions["hbnb_facade"]
        self.owner = self.user("Ana")
        self.author = self.user("Luis")
        self.place = self.home("Casa")
        self.url = PLACES + self.place
        self.data = dict(text="Excelente ubicación", rating=5,
                         user_id=self.author, place_id=self.place)

    def user(self, name):
        data = dict(password="test-only", first_name=name, last_name="Ríos",
                    email=name.lower().replace("í", "i") + "@example.org")
        return self.admin.post(USERS, json=data).json["id"]

    def home(self, title):
        data = dict(title=title, owner_id=self.owner, price=95,
                    latitude=18, longitude=-66)
        sign_in(self.client, self.owner)
        result = self.client.post(PLACES, json=data)
        sign_in(self.client, self.author)
        return result.json["id"]

    def create(self, **changes):
        sign_in(self.client, changes.get("user_id", self.author))
        result = self.client.post(REV, json=dict(self.data, **changes))
        sign_in(self.client, self.author)
        self.assertEqual(result.status_code, 201, result.data)
        return result.json

    def test_empty(self):
        for url in (REV, self.url + "/reviews", self.url + "/reviews/"):
            result = self.client.get(url)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json, [])

    def test_create(self):
        item = self.create()
        self.assertEqual(UUID(item["id"]).version, 4)
        self.assertEqual(item, dict(self.data, id=item["id"]))

    def test_get_by_id(self):
        item = self.create()
        response = self.client.get(REV + item["id"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, item)

    def test_list_and_filter(self):
        first = self.create()
        second = self.create(place_id=self.home("Villa"))
        third = self.create(user_id=self.user("Eva"))
        self.assertCountEqual(self.client.get(REV).json, [first, second, third])
        self.assertCountEqual(self.client.get(self.url + "/reviews").json,
                              [first, third])

    def test_embedded_reviews(self):
        item = self.create()
        self.assertEqual(self.client.get(self.url).json["reviews"], [item])
        self.assertEqual(self.client.get(PLACES).json[0]["reviews"], [item])

    def test_rating_limits(self):
        for value in (0, 6, 2.5, "4", False, None):
            data = dict(self.data, rating=value)
            self.assertEqual(self.client.post(REV, json=data).status_code, 400)
        item = self.create(rating=1)
        self.assertEqual(item["rating"], 1)
        self.assertEqual(self.client.get(REV).json, [item])

    def test_invalid_text(self):
        for text in ("", "  ", None, 5, [], {}):
            data = dict(self.data, text=text)
            self.assertEqual(self.client.post(REV, json=data).status_code, 400)
        self.assertEqual(self.client.get(self.url).json["reviews"], [])

    def test_invalid_references(self):
        for key in ("place_id", "user_id"):
            for value in ("missing", "", None, [], {}):
                data = dict(self.data, **{key: value})
                res = self.client.post(REV, json=data)
                self.assertEqual(res.status_code, 400)
        self.assertEqual(self.service.get_user(self.author).reviews, [])
        self.assertEqual(self.service.get_place(self.place).reviews, [])
        self.assertEqual(self.service.get_all_reviews(), [])

    def test_required_fields(self):
        for key in ("text", "rating", "place_id"):
            data = self.data.copy()
            del data[key]
            self.assertEqual(self.client.post(REV, json=data).status_code, 400)

    def test_invalid_body(self):
        for body in ([], {}, dict(self.data, id="fake")):
            self.assertEqual(self.client.post(REV, json=body).status_code, 400)
        res = self.client.post(REV, data="{", content_type="application/json")
        self.assertEqual(res.status_code, 400)

    def test_update(self):
        item = self.create()
        url = REV + item["id"]
        result = self.client.put(url, json={"text": "Muy buena", "rating": 4})
        self.assertEqual(result.status_code, 200)
        expected = dict(item, text="Muy buena", rating=4)
        self.assertEqual(result.json, expected)
        self.assertEqual(self.client.get(self.url).json["reviews"], [expected])
        self.assertEqual(self.client.get(self.url + "/reviews").json, [expected])

    def test_partial_update(self):
        item = self.create()
        res = self.client.put(REV + item["id"], json={"rating": 3})
        self.assertEqual(res.json, dict(item, rating=3))

    def test_failed_update(self):
        item = self.create()
        url = REV + item["id"]
        for data in ({}, {"text": "Changed", "rating": 10}, {"text": " "},
                     {"id": "fake"}, {"user_id": self.owner, "rating": 2},
                     {"place_id": self.home("B"), "text": "Moved"}):
            self.assertEqual(self.client.put(url, json=data).status_code, 400)
            self.assertEqual(self.client.get(url).json, item)

    def test_delete(self):
        item = self.create()
        url = REV + item["id"]
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.get(REV).json, [])
        self.assertEqual(self.client.get(self.url + "/reviews").json, [])
        self.assertEqual(self.client.get(self.url).json["reviews"], [])
        self.assertEqual(self.service.get_user(self.author).reviews, [])
        self.assertEqual(self.client.get(USERS + self.author).status_code, 200)

    def test_delete_keeps_other_reviews(self):
        first = self.create()
        second = self.create(user_id=self.user("María"))
        self.client.delete(REV + first["id"])
        self.assertEqual(self.client.get(self.url).json["reviews"], [second])

    def test_missing_review(self):
        url = REV + "missing"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.put(url, json={"rating": 2}).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_missing_place(self):
        self.assertEqual(self.client.get(PLACES + "missing/reviews").status_code, 404)

    def test_nested_collection_read_only(self):
        url = self.url + "/reviews"
        self.assertEqual(self.client.post(url, json=self.data).status_code, 405)
        self.assertEqual(self.client.delete(url).status_code, 405)

    def test_swagger_contract(self):
        spec = self.client.get("/swagger.json").json
        paths = spec["paths"]
        self.assertTrue({"get", "put", "delete"} <= set(paths[REV + "{review_id}"]))
        self.assertIn("get", paths[PLACES + "{place_id}/reviews"])
        place = spec["definitions"]["Place"]["properties"]
        self.assertEqual(place["reviews"]["items"]["$ref"], "#/definitions/Review")
        self.assertIn("Review", spec["definitions"])

    def test_failed_storage_cleans_links(self):
        from unittest.mock import patch
        with patch.object(self.service.review_repo, "add", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.service.create_review(self.data)
        self.assertEqual(self.service.get_user(self.author).reviews, [])
        self.assertEqual(self.service.get_place(self.place).reviews, [])
