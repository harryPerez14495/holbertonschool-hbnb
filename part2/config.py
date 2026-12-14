"""Flask configuration for the HBnB application."""
import os


class Config:
    """Share settings across environments."""

    SECRET_KEY = os.getenv("SECRET_KEY")
    DEBUG = False


class DevelopmentConfig(Config):
    """Enable debugging for local development."""

    DEBUG = True


class TestingConfig(Config):
    """Propagate application errors to tests."""

    TESTING = True


config = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "default": Config,
}
