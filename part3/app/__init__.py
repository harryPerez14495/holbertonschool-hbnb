"""Application factory for independently configured HBnB instances."""
from collections.abc import Mapping

from flask import Flask
from flask_bcrypt import Bcrypt
from flask_restx import Api

from app.api.v1 import namespaces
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
    elif config_class is not None:
        app.config.from_object(config_class)

    app.extensions["bcrypt"] = Bcrypt(app)
    app.extensions["hbnb_facade"] = HBnBFacade()
    api = Api(app, version="1.0", title="HBnB API",
              description="HBnB Application API", doc="/api/v1/")
    for namespace in namespaces:
        api.add_namespace(namespace, path="/api/v1/" + namespace.name)
    return app
