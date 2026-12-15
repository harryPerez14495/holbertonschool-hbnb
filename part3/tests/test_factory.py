"""Verify configuration loading, instance isolation and API registration."""
import unittest
from unittest.mock import patch

from flask import Flask

from app import create_app, db
from config import Config
from config import DevelopmentConfig, ProductionConfig, TestingConfig


class FactoryTests(unittest.TestCase):
    def setUp(self):
        uri = patch.object(Config, "SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
        uri.start()
        self.addCleanup(uri.stop)

    def test_default(self):
        app = create_app()
        self.assertIsInstance(app, Flask)
        self.assertTrue(app.debug)
        self.assertFalse(app.testing)

    def test_named_profiles(self):
        for name, flags in (("development", (True, False)),
                            ("testing", (False, True)),
                            ("production", (False, False))):
            with self.subTest(name=name):
                app = create_app(name)
                self.assertEqual((app.debug, app.testing), flags)

    def test_class(self):
        self.assertTrue(create_app(config_class=DevelopmentConfig).debug)
        self.assertFalse(create_app(ProductionConfig).debug)

    def test_dotted_path(self):
        app = create_app("config.TestingConfig")
        self.assertTrue(app.testing)
        self.assertFalse(app.debug)

    def test_object_instance(self):
        settings = TestingConfig()
        settings.CUSTOM_OPTION = "local"
        settings.lowercase = "ignored"
        app = create_app(settings)
        self.assertEqual(app.config["CUSTOM_OPTION"], "local")
        self.assertNotIn("lowercase", app.config)

    def test_mapping(self):
        app = create_app({"TESTING": True, "DEBUG": False, "LIMIT": 42})
        self.assertTrue(app.testing)
        self.assertFalse(app.debug)
        self.assertEqual(app.config["LIMIT"], 42)

    def test_unknown_profile(self):
        with self.assertRaises(ValueError):
            create_app("develpment")

    def test_isolated_instances(self):
        first = create_app("testing")
        second = create_app("production")
        first.config["ONLY_HERE"] = True
        self.assertNotIn("ONLY_HERE", second.config)
        self.assertIsNot(first.extensions["hbnb_facade"],
                         second.extensions["hbnb_facade"])
        self.assertFalse(second.testing)

    def test_api_available_across_profiles(self):
        for name in ("development", "testing", "production"):
            app = create_app(name)
            with app.app_context():
                db.create_all()
            client = app.test_client()
            self.assertEqual(client.get("/api/v1/").status_code, 200)
            spec = client.get("/swagger.json").get_json()
            for entity in ("users", "amenities", "places", "reviews"):
                url = f"/api/v1/{entity}/"
                self.assertIn(url, spec["paths"])
                self.assertEqual(client.get(url).get_json(), [])
