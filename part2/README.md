# HBnB · Part 2 · Tasks 0–6

Flask-RESTX exposes user profiles, amenities, places and reviews through a facade and in-memory repositories.
Restarting the service clears the data. Use test data only.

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
- `app/api/v1/` implements users, amenities, places and reviews.
- `app/models/` contains the core entities.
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
Run the tests and review the Swagger response together. Request the
manual QA review after completing the full Part 2 assignment.

## Task 1 — Core business logic

The models now live in app/models. Task 2 adds user resources below.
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

## Task 2 — User endpoints

The Swagger UI is at /api/v1/. Send JSON with Content-Type application/json.
No authentication or role management is enabled. Run only on a local test server.

| Method | Path | Input | Success |
| --- | --- | --- | --- |
| POST | /api/v1/users/ | first_name, last_name, email | 201 profile |
| GET | /api/v1/users/ | none | 200 array, initially [] |
| GET | /api/v1/users/{user_id} | none | 200 profile |
| PUT | /api/v1/users/{user_id} | one or more of first_name, last_name, email | 200 updated profile |

A profile contains exactly id, first_name, last_name and email. The id is a UUID
string. Duplicate email, missing required fields, invalid JSON and unsupported
fields return 400. A missing user returns 404 for valid requests. Errors from
the handlers have the form `{"error":"User not found"}`. DELETE returns 405.
An optional password on registration is hashed with Werkzeug. Neither the
password nor its hash is serialized. PUT preserves omitted fields and rejects
password, id and is_admin. Email uniqueness is case insensitive.

Start the server with `.venv/bin/python run.py`. In a second terminal run

```bash
url=http://127.0.0.1:5000/api/v1/users/
profile=$(curl -fsS -H 'Content-Type: application/json' -d '{"first_name":"Ana","last_name":"Diaz","email":"ana@example.org"}' "$url")
echo "$profile"
uid=$(echo "$profile" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -i "$url"
curl -i "${url}${uid}"
curl -i -X PUT -H 'Content-Type: application/json' -d '{"first_name":"Eva"}' "${url}${uid}"
```

Run the HTTP tests independently with `.venv/bin/python -m unittest -v tests.test_users_api`.

## Task 3 — Amenity endpoints

All writes accept a JSON object with a single name string. The Amenity model
trims surrounding whitespace and accepts 1–50 characters. Names need not be
unique. Use the UUID to address a specific amenity. Responses expose only
id and name. Renaming preserves existing links to places.

| Method | Path | Success |
| --- | --- | --- |
| POST | /api/v1/amenities/ | 201 created amenity |
| GET | /api/v1/amenities/ | 200 array of amenities, initially [] |
| GET | /api/v1/amenities/{amenity_id} | 200 amenity |
| PUT | /api/v1/amenities/{amenity_id} | 200 updated amenity |

Invalid payloads return 400. Unknown IDs return 404 with
`{"error":"Amenity not found"}`. DELETE is unavailable (405).
Run the server with `.venv/bin/python run.py` and use another terminal for cURL.

```bash
url=http://127.0.0.1:5000/api/v1/amenities/
item=$(curl -fsS -H 'Content-Type: application/json' -d '{"name":"Wi-Fi"}' "$url")
echo "$item"
aid=$(echo "$item" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -i "$url"
curl -i "${url}${aid}"
curl -i -X PUT -H 'Content-Type: application/json' -d '{"name":"Pool"}' "${url}${aid}"
```

Run `.venv/bin/python -m unittest -v tests.test_amenities_api` for just this task.

## Task 4 — Place endpoints

| Method | Route | Successful response |
| --- | --- | --- |
| POST | /api/v1/places/ | 201 with a new place |
| GET | /api/v1/places/ | 200 with a list of places |
| GET | /api/v1/places/{place_id} | 200 with one place |
| PUT | /api/v1/places/{place_id} | 200 with the updated place |

Send a JSON object. A new place requires title (1–100 characters), a
positive numeric price, latitude from −90 to 90, longitude from −180 to 180
and an existing owner_id. Both coordinate intervals include their endpoints.
The description and amenities are optional. An omitted description returns empty text. For writes, amenities is an array
of distinct existing amenity IDs. PUT keeps omitted fields, replaces supplied
amenities and clears links for an empty array. The owner cannot be changed.
Every place response contains id, title, description, price, latitude,
longitude, owner_id, owner (id, first_name, last_name) and amenities (id, name).
Places include a read-only reviews array. Invalid data or references return 400.
A missing place returns 404. DELETE returns 405.

Start the server once with `.venv/bin/python run.py`. In another terminal use
the same server for every call because the repositories are in memory.

```bash
api=http://127.0.0.1:5000/api/v1
post() { curl -fsS -H 'Content-Type: application/json' -d "$2" "$api/$1/"; }
read_id() { python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'; }
owner=$(post users '{"first_name":"Luz","last_name":"Rios","email":"luz@example.org"}' | read_id)
wifi=$(post amenities '{"name":"Wi-Fi"}' | read_id)
data=$(printf '{"title":"Casa en Ponce","price":95,"latitude":18.01,"longitude":-66.61,"owner_id":"%s","amenities":["%s"]}' "$owner" "$wifi")
place=$(post places "$data" | read_id)
curl -i "$api/places/"
curl -i "$api/places/$place"
curl -i -X PUT -H 'Content-Type: application/json' -d '{"price":110}' "$api/places/$place"
```

Run `.venv/bin/python -m unittest -v tests.test_places_api` for this task.

## Task 5 — Review endpoints

| Method | Route | Success |
| --- | --- | --- |
| POST | /api/v1/reviews/ | 201 with the created review |
| GET | /api/v1/reviews/ | 200 with an array of reviews |
| GET | /api/v1/reviews/{review_id} | 200 with one review |
| PUT | /api/v1/reviews/{review_id} | 200 with the updated review |
| DELETE | /api/v1/reviews/{review_id} | 200 with a confirmation message |
| GET | /api/v1/places/{place_id}/reviews | 200 with this place's reviews |

Send text (nonblank), rating (integer 1–5), user_id and place_id as JSON.
The server adds an id. Both referenced objects must already exist. PUT accepts
text, rating or both. It cannot transfer a review to another author or place.
Invalid input and invalid creation references return 400. Unknown resource
IDs on item routes return 404. Existing places without reviews return [] on
the nested route. Place responses embed the same reviews without expanding
author or place objects. DELETE removes the review from storage and both
relationships. Users, amenities and places do not support DELETE.

In the same shell used for the Task 4 example, use the existing place and
server. Run the example once with a fresh test email.

```bash
author=$(post users '{"first_name":"Luis","last_name":"Cruz","email":"guest@example.org"}' | read_id)
body=$(printf '{"text":"Great stay","rating":5,"user_id":"%s","place_id":"%s"}' "$author" "$place")
rid=$(post reviews "$body" | read_id)
curl -i "$api/reviews/"
curl -i "$api/reviews/$rid"
curl -i -X PUT -H 'Content-Type: application/json' -d '{"rating":4}' "$api/reviews/$rid"
curl -i "$api/places/$place/reviews"
curl -i -X DELETE "$api/reviews/$rid"
curl -i "$api/places/$place/reviews"
```

Run `.venv/bin/python -m unittest -v tests.test_reviews_api` for this task
and `.venv/bin/python -m unittest discover -v` for the complete suite.

## Task 6 — Testing and validation

Use Python 3.10+, the dependencies in requirements.txt and the cURL executable.
From part2, run the following commands to review the suite and repeat the audit.

```bash
.venv/bin/python -m unittest discover -v
.venv/bin/python validate_api.py
```

The second command repeats unittest and sends cURL requests to an isolated
server. It writes [the report](TEST_REPORT.md) and the [Swagger export](swagger.json).
Both files are regenerated on each run. The exit status is nonzero on failure.
The runner never contacts production or changes an already running app.

For manual QA start `.venv/bin/python run.py`. Open /api/v1/ in the sandbox
port preview for port 5000. Use the request examples above. Try a duplicate
email (400), a missing resource (404) and DELETE on an amenity (405).
Check that PUT preserves omitted fields, rating accepts only integers 1–5
and a failed place edit leaves the original record unchanged. Use only test data.
