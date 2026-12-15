"""Regression tests for cross-resource validation and API documentation."""
import unittest
from tests.session import sign_in, admin_client
from jsonschema import Draft4Validator

from app import create_app


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app("testing").test_client()
        self.admin = admin_client(self.client.application)
        self.user = self.admin.post("/api/v1/users/", json=dict(
            password="test-only", first_name="Luis", last_name="Ríos", email="luis@example.org")).json
        sign_in(self.client, self.user["id"])
        self.fields = dict(title="Casa", price=10, latitude=0, longitude=0,
                           owner_id=self.user["id"])
        self.url = "/api/v1/places/"

    def test_default_place_matches_swagger(self):
        definitions = self.client.get("/swagger.json").json["definitions"]
        schema = {"definitions": definitions, "$ref": "#/definitions/Place"}
        place = self.client.post(self.url, json=self.fields)
        self.assertEqual(place.status_code, 201)
        Draft4Validator(schema).validate(place.json)
        self.assertEqual(place.json["description"], "")

    def test_description_type_on_both_writes(self):
        url = self.url + self.client.post(self.url, json=self.fields).json["id"]
        for bad in (None, 1, False, [], {}):
            with self.subTest(value=bad):
                data = dict(self.fields, description=bad)
                self.assertEqual(self.client.post(self.url, json=data).status_code, 400)
                self.assertEqual(self.client.put(url, json=data).status_code, 400)
        self.assertEqual(len(self.client.get(self.url).json), 1)
        self.assertEqual(self.client.get(url).json["description"], "")

    def test_nonfinite_numbers(self):
        for key in ("price", "latitude", "longitude"):
            for value in (float("nan"), float("inf"), -float("inf")):
                data = dict(self.fields, **{key: value})
                self.assertEqual(self.client.post(self.url, json=data).status_code, 400)

    def test_invalid_registration_cannot_change_role(self):
        uid = self.user["id"]
        for key in ("is_admin", "id", "password", "created_at"):
            res = self.client.put("/api/v1/users/" + uid, json={key: "changed"})
            self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get("/api/v1/users/" + uid).json, self.user)

    def test_nested_review_cannot_be_injected(self):
        data = dict(self.fields, reviews=[{"rating": 5, "text": "fake"}])
        self.assertEqual(self.client.post(self.url, json=data).status_code, 400)
        self.assertEqual(self.client.get("/api/v1/reviews/").json, [])

    def test_non_json_bodies(self):
        for collection in ("users", "amenities", "places", "reviews"):
            result = self.admin.post("/api/v1/" + collection + "/",
                                      data="{}", content_type="text/plain")
            self.assertEqual(result.status_code, 400)
            self.assertIn("error", result.json)
