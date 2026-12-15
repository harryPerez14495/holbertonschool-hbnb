"""Check real bidirectional links, database constraints and upgrades."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app import create_app, db
from app.models import Place, Review, User
from app.models.place import place_amenity


class RelationshipTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "links.sqlite"
        self.boot()
        self.addCleanup(self.close)
        self.host = self.account("host")
        self.guest = self.account("guest")
        self.wifi = self.service.create_amenity({"name": "Wi-Fi"}).id
        self.home = self.listing("Casa")
        self.villa = self.listing("Villa")
        self.review = self.service.create_review(dict(
            text="Great", rating=5, place_id=self.home, user_id=self.guest)).id

    def boot(self):
        self.app = create_app(dict(TESTING=True, BCRYPT_LOG_ROUNDS=4,
                                   SQLALCHEMY_DATABASE_URI="sqlite:///" + str(self.path)))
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

    def account(self, name):
        return self.service.create_user(dict(
            first_name=name, last_name="Test", email=name+"@example.org",
            password="fixture")).id

    def listing(self, title):
        return self.service.create_place(dict(
            title=title, latitude=18, longitude=-66, price=80,
            owner_id=self.host, amenities=[self.wifi])).id

    def test_owner_bidirectional(self):
        self.restart()
        host = self.service.get_user(self.host)
        self.assertCountEqual([p.id for p in host.places], [self.home, self.villa])
        self.assertIs(self.service.get_place(self.home).owner, host)
        self.assertEqual(self.service.get_places_by_user(self.guest), [])

    def test_review_bidirectional(self):
        extra = self.account("second")
        self.service.create_review(dict(
            text="Nice", rating=4, user_id=extra, place_id=self.home))
        self.restart()
        review = self.service.get_review(self.review)
        self.assertIs(review.user, self.service.get_user(self.guest))
        self.assertIs(review.place, self.service.get_place(self.home))
        self.assertEqual(self.service.get_reviews_by_user(self.guest), [review])
        self.assertCountEqual([r.user_id for r in self.service.get_reviews_by_place(
            self.home)], [extra, self.guest])

    def test_shared_amenities(self):
        pool = self.service.create_amenity({"name": "Pool"}).id
        self.service.update_place(self.home, {"amenities": [pool, self.wifi]})
        self.restart()
        wifi = self.service.get_amenity(self.wifi)
        self.assertCountEqual([p.id for p in wifi.places], [self.home, self.villa])
        self.assertCountEqual([a.id for a in self.service.get_place(self.home).amenities],
                              [pool, self.wifi])
        self.service.update_place(self.home, {"amenities": []})
        self.restart()
        self.assertEqual(self.service.get_place(self.home).amenities, [])
        self.assertEqual(self.service.get_amenity(self.wifi).places,
                         [self.service.get_place(self.villa)])

    def test_atomic_update(self):
        with self.assertRaises(ValueError):
            self.service.update_place(self.home, {"price": -1, "amenities": []})
        self.restart()
        place = self.service.get_place(self.home)
        self.assertEqual(place.price, 80)
        self.assertEqual([a.id for a in place.amenities], [self.wifi])

    def test_foreign_keys(self):
        self.restart()
        schema = inspect(db.engine)
        self.assertEqual(len(schema.get_foreign_keys("place_amenity")), 2)
        self.assertEqual(db.session.execute(db.text("PRAGMA foreign_keys")).scalar(), 1)
        for model, key in ((Place, "owner_id"), (Review, "place_id"), (Review, "user_id")):
            for value in ("missing", None):
                with self.assertRaises(IntegrityError):
                    db.session.execute(db.update(model).values(**{key: value}))
                db.session.rollback()

    def test_duplicate_link_blocked(self):
        with self.assertRaises(IntegrityError):
            db.session.execute(place_amenity.insert().values(
                place_id=self.home, amenity_id=self.wifi))
        db.session.rollback()
        self.assertEqual(len(self.service.get_place(self.home).amenities), 1)

    def test_duplicate_review_blocked_in_database(self):
        duplicate = Review("Again", 2, user_id=self.guest, place_id=self.home)
        with self.assertRaises(IntegrityError):
            self.service.review_repo.add(duplicate)
        self.assertEqual(len(self.service.get_all_reviews()), 1)

    def test_delete_place_cascades(self):
        self.service.delete_place(self.home)
        self.restart()
        self.assertIsNone(self.service.get_review(self.review))
        self.assertEqual(self.service.get_user(self.guest).reviews, [])
        self.assertEqual([p.id for p in self.service.get_amenity(self.wifi).places],
                         [self.villa])
        self.assertIsNotNone(self.service.get_user(self.host))

    def test_delete_amenity_keeps_places(self):
        self.service.delete_amenity(self.wifi)
        self.restart()
        self.assertEqual(len(self.service.get_all_places()), 2)
        self.assertEqual(self.service.get_place(self.home).amenities, [])

    def test_database_protects_linked_users(self):
        for uid in (self.host, self.guest):
            with self.assertRaises(IntegrityError):
                db.session.execute(db.delete(User).where(User.id == uid))
            db.session.rollback()

    def test_api_permissions_after_restart(self):
        self.restart()
        client = self.app.test_client()
        for name, expected in (("guest", 403), ("host", 200)):
            result = client.post("/api/v1/auth/login", json=dict(
                email=name+"@example.org", password="fixture"))
            headers = {"Authorization": "Bearer " + result.json["access_token"]}
            url = "/api/v1/places/" + self.home
            self.assertEqual(client.put(url, json={"price": 100},
                                        headers=headers).status_code, expected)
        result = client.get(url).json
        self.assertEqual(result["owner"]["id"], self.host)
        self.assertEqual(result["reviews"][0]["user_id"], self.guest)
        self.assertEqual(result["amenities"][0]["id"], self.wifi)


class UpgradeTests(unittest.TestCase):
    def test_amenity_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.db"
            config = dict(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite:///" + str(path))
            conn = sqlite3.connect(path)
            self.addCleanup(conn.close)
            conn.executescript("""
                CREATE TABLE amenities(id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    created_at DATETIME, updated_at DATETIME);
                INSERT INTO amenities(id, name) VALUES ('a', 'WiFi');
            """)
            for _ in range(2):
                app = create_app(config)
                with app.app_context():
                    db.engine.dispose()
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO amenities(id, name) VALUES ('b', 'WiFi')")
            conn.rollback()
            self.assertEqual(conn.execute("SELECT id, name FROM amenities").fetchall(),
                             [('a', 'WiFi')])

    def test_amenity_duplicates_stop_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "duplicates.db"
            conn = sqlite3.connect(path)
            self.addCleanup(conn.close)
            conn.executescript("""
                CREATE TABLE amenities(id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    created_at DATETIME, updated_at DATETIME);
                INSERT INTO amenities(id, name) VALUES ('a', 'WiFi'), ('b', 'WiFi');
            """)
            before = list(conn.iterdump())
            with self.assertRaisesRegex(RuntimeError, "Duplicate amenity names"):
                create_app(dict(TESTING=True, SQLALCHEMY_DATABASE_URI="sqlite:///" + str(path)))
            self.assertEqual(list(conn.iterdump()), before)

    def test_legacy_rows_are_not_assigned_to_random_users(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "previous.db"
            connection = sqlite3.connect(path)
            connection.executescript("""
                CREATE TABLE places(id, created_at, updated_at, title,
                    description, price, latitude, longitude);
                CREATE TABLE reviews(id, created_at, updated_at, text, rating);
                INSERT INTO places (id, title) VALUES ('old', 'Casa');
                INSERT INTO reviews (id, text) VALUES ('previous', 'Good');
            """)
            connection.close()
            for _ in range(2):
                app = create_app(dict(TESTING=True, SQLALCHEMY_DATABASE_URI=
                                      "sqlite:///" + str(path)))
                with app.app_context():
                    with db.engine.connect() as conn:
                        for table, field, expected in (("places", "title", "Casa"),
                                                       ("reviews", "text", "Good")):
                            sql = f"SELECT {field} FROM task7_{table}"
                            self.assertEqual(conn.exec_driver_sql(sql).scalar(), expected)
                            sql = f"SELECT count(*) FROM {table}"
                            self.assertEqual(conn.exec_driver_sql(sql).scalar(), 0)
                    db.engine.dispose()
