"""Create an isolated Flask application for each environment."""
from flask import Flask
from flask_restx import Api

from app.api.v1 import namespaces
from app.services import HBnBFacade
from config import config


def create_app(config_class="default"):
    """Build the API and initialize one facade per application."""
    app = Flask(__name__)
    settings = config.get(config_class, config_class)
    app.config.from_object(settings)
    app.extensions["hbnb_facade"] = HBnBFacade()
    api = Api(app, version="1.0", title="HBnB API",
              description="HBnB Application API", doc="/api/v1/")
    for namespace in namespaces:
        api.add_namespace(namespace, path="/api/v1/" + namespace.name)
    return app
