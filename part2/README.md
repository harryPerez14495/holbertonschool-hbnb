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

## Task 1 — Core business logic

The models now live in app/models. HTTP resources remain for subsequent tasks.
Run `.venv/bin/python -m unittest discover -v` from part2.

```python
from app.models import User, Place, Amenity, Review

owner = User("Ana", "Díaz", "ana@example.org")
guest = User("Luis", "Cruz", "luis@example.org")
home = Place("Casa", "Ponce", 85, 18.01, -66.61, owner)
home.add_amenity(Amenity("Wi-Fi"))
review = Review("Great stay", 5, home, guest)
assert review in home.reviews and home in owner.places
home.update({"price": 95})
```

### Design assumptions to compare with the team diagrams

- IDs are UUID4 strings. Timestamps are UTC. Updates validate the whole
  dictionary before changing fields. Identity, timestamps and relationships
  cannot be overwritten through update().
- User names and amenity names allow 1–50 characters. Titles allow 1–100.
  Descriptions are optional. Prices are positive. Latitude and longitude
  include both limits (±90 and ±180). Ratings are integers from 1 to 5.
- Use HBnBFacade.create_user and update_user to enforce unique normalized
  email addresses within one repository. Direct model changes only check
  email format. Role permissions are outside this task.
- Place construction links the owner. Review construction links its place
  and author. Re-adding the same review or amenity is safe. Collection
  properties return snapshots. Use add_amenity/remove_amenity and
  add_review/remove_review to maintain links. Removing a link does not
  delete a stored record. Persistence is explicit through the repositories.
