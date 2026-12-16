"""Serve Part 4 and Part 3 from one development origin."""
import argparse
from pathlib import Path
import secrets
import sys

from flask import abort, redirect, request, send_from_directory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "part3"))
from app import create_app  # noqa: E402

FILES = {"index.html", "login.html", "place.html", "add_review.html",
         "styles.css", "scripts.js", "images/icon.png", "images/logo.png"}


def build_app(demo=False):
    """Use a disposable in-memory database only when requested."""
    app = create_app("testing" if demo else "development")

    @app.before_request
    def home():
        if request.path == "/" and request.method in ("GET", "HEAD"):
            return redirect("index.html")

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

            service = app.extensions["hbnb_facade"]

            host = service.create_user(dict(
                first_name="Ana",
                last_name="Rivera",
                email="host@example.com",
                password=secrets.token_urlsafe(24)
            ))

            listings = [
                ("Ponce Garden Camp",
                 "Beautiful campsite in Ponce.",
                 10, 18.01, -66.61),
                ("Old San Juan Room",
                 "Private room in San Juan.",
                 50, 18.47, -66.12),
                ("Adjuntas Cabin",
                 "Beautiful mountain cabin.",
                 100, 18.16, -66.72),
                ("Rincón Beach House",
                 "Amazing ocean views.",
                 150, 18.34, -67.25)
            ]

            for title, description, price, lat, lon in listings:
                service.create_place(dict(
                    title=title,
                    description=description,
                    price=price,
                    latitude=lat,
                    longitude=lon,
                    owner_id=host.id
                ))

        print("Demo: demo@example.com", "Password:", password, flush=True)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    server = build_app(parser.parse_args().demo)
    server.run(host="127.0.0.1", port=8080, debug=False, use_reloader=False)
