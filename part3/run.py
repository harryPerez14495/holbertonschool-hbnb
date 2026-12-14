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
    app.run(host="127.0.0.1")
