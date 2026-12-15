"""Verify standalone SQLite scripts and interoperability with the Flask API."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from uuid import UUID

import bcrypt

from app import create_app, db

SQL = Path(__file__).resolve().parents[1] / "sql"
ADMIN = "36c9050e-ddd3-4c3b-9731-9f487208aace"


class SQLScriptTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sql-test.db"
        self.conn = sqlite3.connect(self.path)
        self.addCleanup(self.conn.close)
        self.run_sql("schema.sql")
        self.run_sql("seed.sql")

    def run_sql(self, name):
        self.conn.executescript((SQL / name).read_text(encoding="utf8"))

    def rows(self, statement, args=()):
        return self.conn.execute(statement, args).fetchall()

    def sample_place(self):
        self.conn.execute("""INSERT INTO places(id,title,price,latitude,longitude,owner_id)
                             VALUES ('home','Villa',80,18,-66,?)""", (ADMIN,))

    def test_tables_and_references(self):
        tables = {r[0] for r in self.rows("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(tables, set(db.metadata.tables))
        for name, table in db.metadata.tables.items():
            fields = self.rows(f"PRAGMA table_info({name})")
            self.assertEqual({f[1] for f in fields}, set(table.columns.keys()))
            keys = self.rows(f"PRAGMA foreign_key_list({name})")
            self.assertEqual({(k[3], k[2], k[4], k[6]) for k in keys},
                             {(fk.parent.name, fk.column.table.name, fk.column.name,
                               fk.ondelete) for fk in table.foreign_keys})
        self.assertEqual(self.rows("PRAGMA foreign_keys"), [(1,)])
        self.assertEqual(self.rows("PRAGMA foreign_key_check"), [])

    def test_seed_admin(self):
        row, = self.rows("SELECT id, first_name, last_name, email, is_admin, password FROM users")
        self.assertEqual(row[:5], (ADMIN, "Admin", "HBnB", "admin@hbnb.io", 1))
        self.assertTrue(bcrypt.checkpw(b"admin1234", row[5].encode()))

    def test_seed_amenities(self):
        pairs = self.rows("SELECT id, name FROM amenities")
        self.assertCountEqual([name for _, name in pairs],
                              ["WiFi", "Swimming Pool", "Air Conditioning"])
        self.assertEqual(len({UUID(key) for key, _ in pairs}), 3)

    def test_repeat_without_overwriting(self):
        self.conn.execute("UPDATE users SET first_name='Changed' WHERE id=?", (ADMIN,))
        self.conn.commit()
        self.run_sql("schema.sql")
        self.run_sql("seed.sql")
        self.assertEqual(self.rows("SELECT first_name FROM users"), [("Changed",)])
        self.assertEqual(self.rows("SELECT count(*) FROM amenities"), [(3,)])

    def test_crud_and_rollback(self):
        before = list(self.conn.iterdump())
        self.run_sql("test_crud.sql")
        self.assertEqual(list(self.conn.iterdump()), before)
        self.assertFalse(self.conn.in_transaction)
        self.assertEqual(self.rows("PRAGMA integrity_check"), [("ok",)])

    def test_unique_email_and_name(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("""INSERT INTO users(id, first_name, last_name, email, password)
                                 SELECT 'dup', first_name, last_name, upper(email), password
                                 FROM users""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO amenities(id,name) VALUES ('dup','WiFi')")

    def test_place_validation_and_owner(self):
        self.sample_place()
        for field, bad in (("price", 0), ("latitude", 91), ("longitude", -181),
                           ("owner_id", "absent")):
            with self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute(f"UPDATE places SET {field}=?", (bad,))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("DELETE FROM users WHERE id=?", (ADMIN,))

    def test_review_constraints(self):
        self.sample_place()
        self.conn.execute("""INSERT INTO users(id,first_name,last_name,email,password)
                             SELECT 'guest','Guest','Test','guest@example.org',password
                             FROM users""")
        query = "INSERT INTO reviews(id,text,rating,user_id,place_id) VALUES (?,'Good',?,?,?)"
        for args in (("a", 0, "guest", "home"), ("b", 6, "guest", "home"),
                     ("c", 4.5, "guest", "home"), ("d", 3, "missing", "home"),
                     ("e", 5, "guest", "missing")):
            with self.assertRaises(sqlite3.IntegrityError):
                self.conn.execute(query, args)
        self.conn.execute(query, ("r", 4, "guest", "home"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(query, ("dup", 5, "guest", "home"))

    def test_join_and_cascade(self):
        self.sample_place()
        query = "INSERT INTO place_amenity SELECT 'home',id FROM amenities"
        self.conn.execute(query)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(query)
        self.conn.execute("DELETE FROM places WHERE id='home'")
        self.assertEqual(self.rows("SELECT * FROM place_amenity"), [])
        self.assertEqual(self.rows("SELECT count(*) FROM amenities"), [(3,)])

    def test_api_uses_sql_created_tables(self):
        app = create_app(dict(SQLALCHEMY_DATABASE_URI="sqlite:///"+str(self.path),
                              AUTO_CREATE_SCHEMA=False, TESTING=False))
        with app.app_context():
            self.addCleanup(db.engine.dispose)
        client = app.test_client()
        login = client.post("/api/v1/auth/login",
                            json=dict(email="admin@hbnb.io", password="admin1234"))
        self.assertEqual(login.status_code, 200)
        headers = {"Authorization": "Bearer " + login.json["access_token"]}
        identity = client.get("/api/v1/auth/protected", headers=headers)
        self.assertTrue(identity.json["is_admin"])
        self.assertEqual(identity.json["user_id"], ADMIN)
        self.assertEqual(len(client.get("/api/v1/amenities/").json), 3)
        created = client.post("/api/v1/amenities/", json={"name": "Patio"}, headers=headers)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.rows("SELECT name FROM amenities WHERE id=?",
                                   (created.json["id"],)), [("Patio",)])

    def test_api_rejects_duplicate_amenity_name(self):
        app = create_app(dict(SQLALCHEMY_DATABASE_URI="sqlite:///"+str(self.path),
                              AUTO_CREATE_SCHEMA=False, TESTING=False))
        with app.app_context():
            self.addCleanup(db.engine.dispose)
        client = app.test_client()
        login = client.post("/api/v1/auth/login",
                            json=dict(email="admin@hbnb.io", password="admin1234"))
        headers = {"Authorization": "Bearer " + login.json["access_token"]}
        url = "/api/v1/amenities/"
        uid = self.rows("SELECT id FROM amenities WHERE name='Swimming Pool'")[0][0]
        for method, path in (("POST", url), ("PUT", url + uid)):
            result = client.open(path, method=method, headers=headers, json={"name": "WiFi"})
            self.assertEqual(result.status_code, 400)
        self.assertEqual(client.get(url + uid).json["name"], "Swimming Pool")
