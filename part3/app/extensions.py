"""Keep each app's bcrypt settings isolated from other factory instances."""
from flask import current_app, has_app_context
from flask_bcrypt import Bcrypt
from flask_sqlalchemy import SQLAlchemy

# Unbound until the model mapping and database setup step.
db = SQLAlchemy()

_default = Bcrypt()


def password_hasher():
    """Use standard bcrypt defaults for standalone model instances."""
    if has_app_context():
        return current_app.extensions["bcrypt"]
    return _default
