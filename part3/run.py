#!/usr/bin/env python3
"""Run the HBnB development server on the local interface."""
import os

from app import create_app
from config import config

profile = os.getenv("HBNB_CONFIG", "default")
if profile not in config:
    raise ValueError(f"Unknown HBNB_CONFIG profile: {profile}")
app = create_app(config_class=config[profile])

if __name__ == "__main__":
    import argparse
    from getpass import getpass

    parser = argparse.ArgumentParser()
    parser.add_argument("--admin", action="store_true",
                        help="Create a temporary local administrator")
    if parser.parse_args().admin:
        email = input("Administrator email: ").strip()
        password = getpass("Administrator password: ")
        with app.app_context():
            app.extensions["hbnb_facade"].create_user(dict(
                first_name="Local", last_name="Admin", email=email,
                password=password, is_admin=True))
        del password
        app.run(host="127.0.0.1", debug=False, use_reloader=False)
    else:
        app.run(host="127.0.0.1")
