# HBnB · Part 2 · Task 0

This package sets up Flask, Flask-RESTX, a service facade and in-memory storage.
It covers project initialization. The domain classes and CRUD routes belong
to later tasks. Swagger may show an empty list of operations at this stage.

## Run locally

Use Python 3.10 or newer. From the repository root run

```bash
cd part2
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest discover -v
python3 run.py
```

The development server listens on 127.0.0.1, port 5000. From another terminal run

```bash
curl -i http://127.0.0.1:5000/api/v1/
curl -i http://127.0.0.1:5000/swagger.json
```

Both requests should return HTTP 200. Press Ctrl+C in the server terminal to stop.
Set SECRET_KEY in the environment before enabling features that use sessions.

## Design

- `app/__init__.py` builds each Flask application and registers the API.
- `app/api/v1/` reserves users, places, reviews and amenities for future routes.
- `app/models/` is the package for future business entities.
- `app/services/` exposes a facade for the current Flask application. Use
  `from app.services import facade` in a request or app context. Outside Flask
  instantiate `HBnBFacade()` directly.
- `app/persistence/repository.py` defines the repository contract. Each model
  must expose an id and an update(data) method. Missing lookups return None.
  Storage rejects missing or duplicate ids and updates that supply an id.
  The model is responsible for validating its remaining fields.
- Each app has four separate repositories. Data disappears on restart and is
  local to one process. A future persistence adapter can implement Repository
  and be passed as the repository factory to HBnBFacade.

## Team review

Check the course starter files and shared branch before integration.
Run the eight tests and review the Swagger response together. Request the
manual QA review after completing the full Part 2 assignment.
