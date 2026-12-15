"""Entity CRUD with required ownership in a disposable database."""
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app import create_app, db
from app.models import Amenity, Place, Review, User
from app.persistence.repository import SQLAlchemyRepository
from tests.session import admin_client

LISTING = dict(title="Casa", description="Ponce", price=80.25,
               latitude=18.01, longitude=-66.61)
RATING = dict(text="Excelente", rating=5)


class EntityPersistenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = dict(TESTING=True, BCRYPT_LOG_ROUNDS=4,
                             SQLALCHEMY_DATABASE_URI="sqlite:///" +
                             str(Path(folder.name) / "task7.sqlite"))
        self.boot()
        self.addCleanup(self.close)
        def account(name):
            return self.service.create_user(dict(first_name=name, last_name="Test",
                email=name+"@fixture.org", password="test-only")).id
        self.owner = account("host")
        self.author = account("visitor")
        self.listing = dict(LISTING, owner_id=self.owner)

    def rating(self):
        place = self.service.create_place(self.listing)
        return dict(RATING, user_id=self.author, place_id=place.id)

    def boot(self):
        self.app = create_app(self.settings)
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.service = self.app.extensions["hbnb_facade"]

    def close(self):
        db.session.remove()
        db.engine.dispose()
        self.ctx.pop()

    def restart(self):
        self.close()
        self.boot()

    def test_schema_with_required_links(self):
        schema = inspect(db.engine)
        self.assertCountEqual(schema.get_table_names(),
                              ["users", "places", "amenities", "reviews", "place_amenity"])
        for model, fields in ((Place, set(self.listing)),
                              (Review, set(RATING) | {"user_id", "place_id"}),
                              (Amenity, {"name"})):
            table = model.__tablename__
            columns = {c["name"] for c in schema.get_columns(table)}
            self.assertEqual(columns, fields | {"id", "created_at", "updated_at"})
            self.assertEqual(schema.get_pk_constraint(table)["constrained_columns"],
                             ["id"])
        for model, count in ((User, 0), (Place, 1), (Review, 2), (Amenity, 0)):
            self.assertEqual(len(schema.get_foreign_keys(model.__tablename__)), count)
            self.assertGreater(len(inspect(model).relationships), 0)

    def test_repository_contract(self):
        for model, data, key, value in (
            (Place, LISTING, "title", "Villa"),
            (Amenity, {"name": "Wi-Fi"}, "name", "Patio"),
            (Review, RATING, "text", "Muy bien"),
        ):
            with self.subTest(entity=model.__name__):
                repo = SQLAlchemyRepository(model)
                if model is Place:
                    data = self.listing
                if model is Review:
                    data = self.rating()
                item = model(**data)
                uid = item.id
                repo.add(item)
                db.session.remove()
                self.assertEqual(repo.get_by_attribute(key, data[key]).id, uid)
                self.assertEqual([obj.id for obj in repo.get_all()], [uid])
                repo.update(uid, {key: value})
                db.session.remove()
                self.assertEqual(getattr(repo.get(uid), key), value)
                repo.delete(uid)
                db.session.remove()
                self.assertIsNone(repo.get(uid))

    def test_place_crud(self):
        uid = self.service.create_place(self.listing).id
        self.restart()
        place = self.service.get_place(uid)
        self.assertEqual({k: getattr(place, k) for k in LISTING}, LISTING)
        self.service.update_place(uid, {"price": 99.75, "title": "Villa"})
        self.restart()
        self.assertEqual(self.service.get_place(uid).price, 99.75)
        self.assertEqual(self.service.get_all_places()[0].title, "Villa")
        self.assertTrue(self.service.delete_place(uid))
        self.restart()
        self.assertIsNone(self.service.get_place(uid))

    def test_review_crud(self):
        uid = self.service.create_review(self.rating()).id
        self.restart()
        self.assertEqual(self.service.get_review(uid).text, RATING["text"])
        self.service.update_review(uid, {"rating": 3})
        self.restart()
        self.assertEqual(self.service.get_all_reviews()[0].rating, 3)
        self.assertTrue(self.service.delete_review(uid))
        self.restart()
        self.assertIsNone(self.service.get_review(uid))

    def test_amenity_crud(self):
        uid = self.service.create_amenity({"name": "Wi-Fi"}).id
        self.restart()
        self.assertEqual(self.service.get_amenity(uid).name, "Wi-Fi")
        self.service.update_amenity(uid, {"name": "Piscina"})
        self.restart()
        self.assertEqual(self.service.get_all_amenities()[0].name, "Piscina")
        self.assertTrue(self.service.delete_amenity(uid))
        self.restart()
        self.assertFalse(self.service.delete_amenity(uid))
        self.assertEqual(self.service.get_all_amenities(), [])

    def test_failed_update_preserves_row(self):
        item = self.service.create_place(self.listing)
        uid = item.id
        for changes in ({"title": "New", "price": 0}, {"latitude": 91},
                        {"longitude": -181}, {"id": "other"}):
            with self.assertRaises(ValueError):
                self.service.place_repo.update(uid, changes)
        self.restart()
        self.assertEqual(self.service.get_place(uid).title, "Casa")

    def test_database_checks_rating(self):
        review = self.service.create_review(self.rating())
        with self.assertRaises(IntegrityError):
            db.session.execute(db.update(Review).values(rating=6))
        db.session.rollback()
        self.assertEqual(review.rating, 5)

    def test_restart_does_not_grant_ownership(self):
        admin = admin_client(self.app)
        credentials = dict(email="guest@example.org", password="fixture")
        profile = dict(credentials, first_name="Guest", last_name="Test")
        self.assertEqual(admin.post("/api/v1/users/", json=profile).status_code, 201)
        place = admin.post("/api/v1/places/", json=LISTING).json
        self.restart()
        client = self.app.test_client()
        url = "/api/v1/places/" + place["id"]
        response = client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["owner"]["id"], place["owner_id"])
        token = client.post("/api/v1/auth/login", json=credentials).json["access_token"]
        client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + token
        self.assertEqual(client.put(url, json={"price": 1}).status_code, 403)
        self.assertEqual(client.delete(url).status_code, 403)
        self.assertEqual(client.post("/api/v1/reviews/", json=dict(
            RATING, place_id=place["id"])).status_code, 201)
