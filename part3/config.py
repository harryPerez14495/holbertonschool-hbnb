"""Configuration profiles for HBnB Part 3."""
import os


class Config:
    """Use conservative defaults and obtain any signing key externally."""

    BCRYPT_LOG_ROUNDS = 12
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
