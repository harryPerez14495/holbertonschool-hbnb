"""Keep each app's bcrypt settings isolated from other factory instances."""
from flask import current_app, has_app_context
from flask_bcrypt import Bcrypt

_default = Bcrypt()


def password_hasher():
    """Use standard bcrypt defaults for standalone model instances."""
    if has_app_context():
        return current_app.extensions["bcrypt"]
    return _default
