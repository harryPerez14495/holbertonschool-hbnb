"""Keep each app's bcrypt settings isolated from other factory instances."""
from flask import current_app, has_app_context
from flask_bcrypt import Bcrypt
from flask_sqlalchemy import SQLAlchemy


def enable_sqlite_keys(connection, record):
    """SQLite requires foreign key enforcement on every new connection."""
    cursor = connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


db = SQLAlchemy(session_options={"expire_on_commit": False})

_default = Bcrypt()


def password_hasher():
    """Use standard bcrypt defaults for standalone model instances."""
    if has_app_context():
        return current_app.extensions["bcrypt"]
    return _default
