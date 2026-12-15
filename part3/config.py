"""Configuration profiles for HBnB Part 3."""
import os
from datetime import timedelta


class Config:
    """Use conservative defaults and obtain any signing key externally."""

    USER_REPOSITORY = "sqlalchemy"
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///hbnb.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    BCRYPT_LOG_ROUNDS = 12
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=15)
    JWT_TOKEN_LOCATION = ["headers"]
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DEBUG = False
    TESTING = False


class DevelopmentConfig(Config):
    """Enable debugging only for local development."""

    DEBUG = True
    AUTO_CREATE_SCHEMA = True


class TestingConfig(Config):
    """Enable Flask's test mode without the interactive debugger."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    BCRYPT_LOG_ROUNDS = 4  # Synthetic test fixtures only.


class ProductionConfig(Config):
    """Keep the debugger and test mode disabled."""

    DEBUG = False
    TESTING = False


config = {
    "default": DevelopmentConfig,
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
