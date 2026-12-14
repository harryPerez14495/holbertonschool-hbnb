# HBnB · Part 3 · Tasks 0–1

The application factory in `app/__init__.py` loads configuration before
initializing the facade and registering Flask-RESTX namespaces. Each app has
a separate configuration and its own in-memory repositories. The API retains
the users, amenities, places and reviews routes developed in Part 2.

## Run from the repository root

For an independent environment using Python 3.10 or later with venv installed:

```bash
cd part3
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -v
.venv/bin/python run.py
```

In the Holberton sandbox the installer builds a dedicated part3/.venv
using the system pip with a local target. From part3 run

```bash
.venv/bin/python -m unittest -v tests.test_passwords
.venv/bin/python -m unittest discover -v
HBNB_CONFIG=development .venv/bin/python run.py
```

In another terminal check the API with `curl -i http://127.0.0.1:5000/swagger.json`.
Swagger UI is at http://127.0.0.1:5000/api/v1/. Stop the server with Ctrl+C.

## Configuration

| HBNB_CONFIG | Class | DEBUG | TESTING |
| --- | --- | --- | --- |
| default or development | DevelopmentConfig | True | False |
| testing | TestingConfig | False | True |
| production | ProductionConfig | False | False |

`run.py` selects a known profile from HBNB_CONFIG. The factory also accepts
a trusted import path, class, settings instance or mapping. Use uppercase keys.

```python
from app import create_app
from config import DevelopmentConfig

local = create_app(DevelopmentConfig)
tests = create_app("config.TestingConfig")
custom = create_app({"TESTING": True, "DEBUG": False})
```

Set SECRET_KEY in the environment before importing the app for features
that require signing. Keep secrets out of Git. Only use the development
server on loopback with synthetic records. The production profile only
configures flags. JWT, access control, SQLAlchemy and database persistence
are separate tasks. Restarting the process clears all data.

## References

- [Flask application factories](https://flask.palletsprojects.com/en/stable/patterns/appfactories/)
- [Flask configuration handling](https://flask.palletsprojects.com/en/stable/config/)

## Task 1 — Password hashing

POST /api/v1/users/ requires first_name, last_name, email and password.
Send a nonblank string of at most 72 UTF-8 bytes. Longer inputs return
400 rather than being truncated. Whitespace in a valid password is preserved.
The model stores a salted bcrypt hash. verify_password checks a candidate
and hash_password replaces the stored hash. The API returns only id,
first_name, last_name and email. The hash is never serialized. PUT cannot
change the password or administrator status. There is no login route yet.

Development and production use cost 12. Only the isolated testing profile
uses cost 4 to speed up synthetic fixtures. Never use it for real accounts.
No data migration is needed for these empty, in-memory repositories.

With the server running on localhost, try the following synthetic example:

```bash
curl -i -H 'Content-Type: application/json' -d '{"first_name":"Ana","last_name":"Diaz","email":"ana@example.org","password":"local-test-only"}' http://127.0.0.1:5000/api/v1/users/
curl -i http://127.0.0.1:5000/api/v1/users/
```

Expect 201 for registration, 200 for listing, and 400 for duplicate emails
or missing passwords. GET /api/v1/users/{user_id} returns 404 for an unknown ID.
Use only synthetic data. Part 2 remains independent and unchanged.
