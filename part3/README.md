# HBnB · Part 3 · Task 0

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

If the sandbox already has Part 2 dependencies, run the following from part3:

```bash
../part2/.venv/bin/python -m unittest -v tests.test_factory
../part2/.venv/bin/python -m unittest discover -v
HBNB_CONFIG=development ../part2/.venv/bin/python run.py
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
