"""Application factory for independently configured HBnB instances."""
import secrets
from collections.abc import Mapping

from flask import Flask
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from flask_jwt_extended.exceptions import JWTExtendedException
from flask_restx import Api
from jwt.exceptions import InvalidTokenError
from sqlalchemy import event

from app.api.v1 import namespaces
from app.extensions import db, enable_sqlite_keys
from app.persistence.repository import InMemoryRepository
from app.persistence.schema import prepare_schema
from app.services import HBnBFacade
from config import Config, config


def create_app(config_class="config.DevelopmentConfig"):
    """Load a profile, import path, settings object or mapping before setup."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if isinstance(config_class, str):
        if config_class in config:
            config_class = config[config_class]
        elif "." not in config_class:
            raise ValueError(f"Unknown HBnB configuration: {config_class}")
    if isinstance(config_class, Mapping):
        app.config.from_mapping(config_class)
        if app.testing and "SQLALCHEMY_DATABASE_URI" not in config_class:
            app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    elif config_class is not None:
        app.config.from_object(config_class)

    key = app.config.get("JWT_SECRET_KEY")
    if key is None:
        app.config["JWT_SECRET_KEY"] = secrets.token_hex(32)
    elif not isinstance(key, str) or len(key.strip().encode()) < 32:
        raise ValueError("JWT_SECRET_KEY requires at least 32 bytes")
    JWTManager(app)
    app.extensions["bcrypt"] = Bcrypt(app)
    backend = app.config["USER_REPOSITORY"]
    if backend == "memory":
        service = HBnBFacade(InMemoryRepository, user_repo=InMemoryRepository())
    elif backend == "sqlalchemy":
        db.init_app(app)
        with app.app_context():
            if db.engine.dialect.name == "sqlite":
                event.listen(db.engine, "connect", enable_sqlite_keys)
        service = HBnBFacade()
        if app.testing or app.config.get("AUTO_CREATE_SCHEMA", False):
            with app.app_context():
                prepare_schema()
    else:
        raise ValueError("Unknown USER_REPOSITORY")
    app.extensions["hbnb_facade"] = service
    auth = {"Bearer": {"type": "apiKey", "in": "header",
                       "name": "Authorization",
                       "description": "Enter Bearer followed by the access token"}}
    api = Api(app, authorizations=auth, version="1.0", title="HBnB API",
              description="HBnB Application API", doc="/api/v1/")

    @api.errorhandler(JWTExtendedException)
    @api.errorhandler(InvalidTokenError)
    def invalid_token(error):
        """Translate token errors intercepted by Flask-RESTX."""
        return {"message": "Valid access token required"}, 401, {
            "WWW-Authenticate": "Bearer"
        }

    for namespace in namespaces:
        api.add_namespace(namespace, path="/api/v1/" + namespace.name)
    return app
