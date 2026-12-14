"""Configuration profiles for HBnB Part 3."""
import os
from datetime import timedelta


class Config:
    """Use conservative defaults and obtain any signing key externally."""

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


class TestingConfig(Config):
    """Enable Flask's test mode without the interactive debugger."""

    TESTING = True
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
