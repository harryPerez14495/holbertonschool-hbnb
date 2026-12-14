#!/usr/bin/env python3
"""Start the local HBnB API."""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run()
