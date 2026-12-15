"""Serve Part 4 and Part 3 from one development origin."""
import argparse
from pathlib import Path
import secrets
import sys

from flask import abort, send_from_directory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "part3"))
from app import create_app  # noqa: E402

FILES = {"index.html", "login.html", "place.html", "add_review.html",
         "styles.css", "scripts.js", "images/icon.png", "images/logo.png"}


def build_app(demo=False):
    """Use a disposable in-memory database only when requested."""
    app = create_app("testing" if demo else "development")

    @app.get("/<path:filename>")
    def client(filename):
        if filename not in FILES:
            abort(404)
        return send_from_directory(ROOT, filename)

    if demo:
        password = secrets.token_urlsafe(16)
        with app.app_context():
            app.extensions["hbnb_facade"].create_user(dict(
                first_name="Demo", last_name="Guest",
                email="demo@example.com", password=password))
        print("Demo: demo@example.com", "Password:", password, flush=True)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    server = build_app(parser.parse_args().demo)
    server.run(host="127.0.0.1", port=8080, debug=False, use_reloader=False)
