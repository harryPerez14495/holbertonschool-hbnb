"""Integration tests for places, users and amenities in an isolated app."""
import unittest
from tests.session import sign_in, admin_client
from uuid import UUID

from app import create_app

URL = "/api/v1/places/"
USERS = "/api/v1/users/"
AMENITIES = "/api/v1/amenities/"


class PlaceApiTests(unittest.TestCase):
    def setUp(self):
        app = create_app("testing")
        ctx = app.app_context()
        ctx.push()
        self.addCleanup(ctx.pop)
        self.client = app.test_client()
        self.admin = admin_client(self.client.application)
        self.service = app.extensions["hbnb_facade"]
        self.owner = self.admin.post(USERS, json={
            "password": "test-only", "first_name": "Ana", "last_name": "Díaz", "email": "ana@example.org"
        }).json
        sign_in(self.client, self.owner["id"])
        self.wifi = self.feature("Wi-Fi")
        self.pool = self.feature("Pool")
        self.data = dict(title="Casa", description="Ponce", price=85.5,
                         latitude=18.01, longitude=-66.61,
                         owner_id=self.owner["id"], amenities=[self.wifi["id"]])

    def feature(self, name):
        return self.admin.post(AMENITIES, json={"name": name}).json

    def create(self, **changes):
        result = self.client.post(URL, json=dict(self.data, **changes))
        self.assertEqual(result.status_code, 201, result.data)
        return result.json

    def test_empty(self):
        result = self.client.get(URL)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json, [])

    def test_create(self):
        item = self.create()
        self.assertEqual(UUID(item["id"]).version, 4)
        self.assertEqual(item["owner"], {k: self.owner[k] for k in
                                         ("id", "first_name", "last_name")})
        self.assertEqual(item["amenities"], [self.wifi])
        self.assertEqual(item["reviews"], [])
        self.assertEqual(self.service.get_place(item["id"]).title, "Casa")

    def test_optional_fields(self):
        del self.data["amenities"], self.data["description"]
        item = self.create()
        self.assertEqual(item["amenities"], [])
        self.assertEqual(item["description"], "")

    def test_list(self):
        items = [self.create(), self.create(title="Villa")]
        self.assertCountEqual(self.client.get(URL).json, items)

    def test_get_related_data(self):
        item = self.create()
        self.client.put(USERS + self.owner["id"], json={"first_name": "Eva"})
        self.admin.put(AMENITIES + self.wifi["id"], json={"name": "Fiber"})
        result = self.client.get(URL + item["id"])
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["owner"]["first_name"], "Eva")
        self.assertEqual(result.json["amenities"][0]["name"], "Fiber")
        self.assertEqual(result.json["reviews"], [])

    def test_missing_required(self):
        for key in ("latitude", "longitude", "title", "price"):
            data = self.data.copy()
            del data[key]
            self.assertEqual(self.client.post(URL, json=data).status_code, 400)

    def test_bad_json(self):
        result = self.client.post(URL, data="{", content_type="application/json")
        self.assertEqual(result.status_code, 400)
        for bad in ([], {}, "bad"):
            self.assertEqual(self.client.post(URL, json=bad).status_code, 400)

    def test_validation(self):
        for key, bad in (("price", 0), ("price", -1), ("price", True),
                         ("price", "5"), ("price", float("inf")),
                         ("latitude", 91), ("latitude", -91),
                         ("longitude", 181), ("longitude", -181),
                         ("title", " "), ("title", "x" * 101),
                         ("reviews", []), ("id", "abc")):
            with self.subTest(key=key, value=bad):
                data = dict(self.data, **{key: bad})
                self.assertEqual(self.client.post(URL, json=data).status_code, 400)
        self.assertEqual(self.service.get_user(self.owner["id"]).places, [])

    def test_boundaries(self):
        for lat, lon in ((-90, 180), (90, -180)):
            item = self.create(latitude=lat, longitude=lon)
            self.assertEqual((item["latitude"], item["longitude"]), (lat, lon))

    def test_invalid_owner(self):
        for value in ("absent", None, {}, [], 5):
            response = self.client.post(URL, json=dict(self.data, owner_id=value))
            self.assertEqual(response.status_code, 400)

    def test_invalid_links_leave_no_place(self):
        wifi = self.wifi["id"]
        for value in ([wifi, "missing"], [wifi, wifi], [None], [{}], None, wifi):
            data = dict(self.data, amenities=value)
            self.assertEqual(self.client.post(URL, json=data).status_code, 400)
        self.assertEqual(self.service.get_all_places(), [])
        self.assertEqual(self.service.get_user(self.owner["id"]).places, [])
        self.assertEqual(self.service.get_amenity(wifi).places, [])

    def test_partial_update(self):
        item = self.create()
        url = URL + item["id"]
        result = self.client.put(url, json={"price": 130})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json, dict(item, price=130))
        self.assertEqual(self.client.get(url).json, result.json)

    def test_replace_and_clear(self):
        item = self.create()
        url = URL + item["id"]
        pool = self.service.get_amenity(self.pool["id"])
        response = self.client.put(url, json={"amenities": [pool.id]})
        self.assertEqual(response.json["amenities"], [self.pool])
        self.assertEqual(pool.places, [self.service.get_place(item["id"])])
        self.assertEqual(self.service.get_amenity(self.wifi["id"]).places, [])
        self.assertEqual(self.client.put(url, json={"amenities": []})
                         .json["amenities"], [])
        self.assertEqual(pool.places, [])
        self.assertEqual(len(self.service.get_all_amenities()), 2)

    def test_failed_updates_are_atomic(self):
        item = self.create()
        url = URL + item["id"]
        for bad in ({"price": 120, "amenities": ["missing"]},
                    {"latitude": 98, "amenities": []},
                    {"price": -2, "title": "Changed"}, {"reviews": []}, {}):
            self.assertEqual(self.client.put(url, json=bad).status_code, 400)
            self.assertEqual(self.client.get(url).json, item)

    def test_owner_protection(self):
        item = self.create()
        other = self.admin.post(USERS, json=dict(
            password="test-only", first_name="Luis", last_name="Cruz", email="luis@example.org")).json
        url = URL + item["id"]
        result = self.client.put(url, json={"owner_id": other["id"]})
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.client.get(url).json, item)

    def test_not_found(self):
        url = URL + "missing"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.put(url, json={"price": 2}).status_code, 404)

    def test_owner_delete(self):
        item = self.create()
        url = URL + item["id"]
        self.assertEqual(self.client.delete(url).status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_swagger(self):
        spec = self.client.get("/swagger.json").json
        self.assertTrue({"get", "post"}.issubset(spec["paths"][URL]))
        detail = spec["paths"][URL + "{place_id}"]
        self.assertTrue({"get", "put"}.issubset(detail))
        self.assertIn("delete", detail)
        self.assertIn("reviews", spec["definitions"]["Place"]["properties"])
