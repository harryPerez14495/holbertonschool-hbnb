"""Expose the service shared by requests within one application."""
from flask import current_app
from werkzeug.local import LocalProxy

from .facade import HBnBFacade

facade = LocalProxy(lambda: current_app.extensions["hbnb_facade"])
