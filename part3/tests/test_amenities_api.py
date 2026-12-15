"""Test the HTTP contract and preservation of place relationships."""
import unittest
from uuid import UUID

from app import create_app
from tests.session import admin_client
from app.models import Place, User

URL = "/api/v1/amenities/"


class AmenityTests(unittest.TestCase):
    def setUp(self):
        app = create_app("testing")
        ctx = app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.client = admin_client(app)
        self.service = app.extensions["hbnb_facade"]

    def create(self, name="Wi-Fi"):
        response = self.client.post(URL, json={"name": name})
        self.assertEqual(response.status_code, 201, response.data)
        return response.json

    def test_unique_names(self):
        self.create("WiFi")
        pool = self.create("Pool")
        duplicate = {"name": "WiFi"}
        self.assertEqual(self.client.post(URL, json=duplicate).status_code, 400)
        url = URL + pool["id"]
        self.assertEqual(self.client.put(url, json=duplicate).status_code, 400)
        self.assertEqual(self.client.get(url).json, pool)

    def test_empty(self):
        result = self.client.get(URL)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json, [])

    def test_create(self):
        item = self.create("  Café  ")
        self.assertEqual(set(item), {"id", "name"})
        self.assertEqual(UUID(item["id"]).version, 4)
        self.assertEqual(item["name"], "Café")
        self.assertEqual(self.service.get_amenity(item["id"]).name, "Café")

    def test_list(self):
        items = [self.create(), self.create("Pool")]
        self.assertCountEqual(self.client.get(URL).json, items)

    def test_retrieve(self):
        item = self.create()
        response = self.client.get(URL + item["id"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, item)

    def test_update(self):
        item = self.create()
        url = URL + item["id"]
        result = self.client.put(url, json={"name": "Parking"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json, dict(item, name="Parking"))
        self.assertEqual(self.client.get(url).json, result.json)
        self.assertEqual(self.client.get(URL).json, [result.json])

    def test_missing(self):
        url = URL + "missing"
        for res in (self.client.get(url), self.client.put(url, json={"name": "A"})):
            self.assertEqual(res.status_code, 404)
            self.assertEqual(res.json, {"error": "Amenity not found"})

    def test_invalid_create(self):
        for bad in ([], {}, {"name": None}, {"name": 3}, {"name": False},
                    {"name": " "}, {"name": "x" * 51}, {"name": "a", "id": "b"}):
            with self.subTest(bad=bad):
                res = self.client.post(URL, json=bad)
                self.assertEqual(res.status_code, 400)
                self.assertIn("error", res.json)
        self.assertEqual(self.client.get(URL).json, [])

    def test_bad_json(self):
        res = self.client.post(URL, data="{", content_type="application/json")
        self.assertEqual(res.status_code, 400)

    def test_failed_update_preserves_data(self):
        item = self.create()
        url = URL + item["id"]
        for bad in ({}, {"name": ""}, {"name": "x" * 51},
                    {"name": "New", "places": []}, {"id": "x"}):
            self.assertEqual(self.client.put(url, json=bad).status_code, 400)
            self.assertEqual(self.client.get(url).json, item)

    def test_length_limit(self):
        self.assertEqual(self.create("a" * 50)["name"], "a" * 50)

    def test_place_links(self):
        item = self.create()
        amenity = self.service.get_amenity(item["id"])
        owner = User("Ana", "Díaz", "ana@example.org", password="test-only")
        place = Place("Casa", "Ponce", 80, 18, -66, owner)
        place.add_amenity(amenity)
        self.service.place_repo.add(place)
        res = self.client.put(URL + item["id"], json={"name": "Pool"})
        self.assertEqual(res.json, dict(item, name="Pool"))
        self.assertEqual(place.amenities[0].name, "Pool")
        self.assertEqual(amenity.places, [place])

    def test_no_delete(self):
        item = self.create()
        url = URL + item["id"]
        self.assertEqual(self.client.delete(url).status_code, 405)
        self.assertEqual(self.client.get(url).json, item)

    def test_swagger(self):
        paths = self.client.get("/swagger.json").json["paths"]
        self.assertTrue({"get", "post"}.issubset(paths[URL]))
        detail = paths[URL + "{amenity_id}"]
        self.assertTrue({"get", "put"}.issubset(detail))
        self.assertNotIn("delete", detail)
