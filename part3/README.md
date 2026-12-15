# HBnB · Part 3 · Tasks 0–5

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
.venv/bin/python run.py --admin
```

In the Holberton sandbox, activate the existing virtual environment
and run the following commands from part3.

```bash
.venv/bin/python -m unittest -v tests.test_passwords
.venv/bin/python -m unittest discover -v
HBNB_CONFIG=development .venv/bin/python run.py --admin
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
configures flags. Role-based access control, SQLAlchemy and database persistence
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
first_name, last_name and email. The hash is never serialized. Only administrators may change passwords. Roles cannot be assigned via HTTP.

Development and production use cost 12. Only the isolated testing profile
uses cost 4 to speed up synthetic fixtures. Never use it for real accounts.
No data migration is needed for these empty, in-memory repositories.

Start the local server with --admin and enter a temporary email and password.
Log in via POST /api/v1/auth/login in Swagger. In a second terminal, use the
resulting access token for this synthetic example:

```bash
read -rs -p "Admin access token: " admin_token
echo
curl -i -H "Authorization: Bearer $admin_token" -H 'Content-Type: application/json' -d '{"first_name":"Ana","last_name":"Diaz","email":"ana@example.org","password":"local-test-only"}' http://127.0.0.1:5000/api/v1/users/
unset admin_token
curl -i http://127.0.0.1:5000/api/v1/users/
```

Expect 201 for registration, 200 for listing, and 400 for duplicate emails
or missing passwords. GET /api/v1/users/{user_id} returns 404 for an unknown ID.
Use only synthetic data. Part 2 remains independent and unchanged.

## Task 2 — JWT authentication

Set JWT_SECRET_KEY to a private random key of at least 32 bytes before starting
the application. For a local session you can run the following in part3.

```bash
export JWT_SECRET_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(32))')"
.venv/bin/python run.py --admin
```

Without that variable each app generates a temporary key. Restarting clears
users and invalidates local tokens. Keep credentials and keys out of Git.
Use HTTPS outside localhost. Never log or share a bearer token.

Register Ana using the example above, then run in a second shell.

```bash
base=http://127.0.0.1:5000/api/v1/auth
token=$(curl -fsS -H 'Content-Type: application/json' -d '{"email":"ana@example.org","password":"local-test-only"}' "$base/login" | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -i "$base/protected"
curl -i -H "Authorization: Bearer $token" "$base/protected"
unset token
```

POST /api/v1/auth/login returns 200 with access_token, 400 for an invalid
body and 401 for invalid credentials. The signed token expires after 15
minutes. Its subject is the user ID and is_admin comes from the stored user.
GET /api/v1/auth/protected returns 401 without a valid access token or 200
with user_id, is_admin and a greeting. In Swagger use Authorize and enter
Bearer followed by a space and the token.
Task 4 enforces role restrictions.

Run `.venv/bin/python -m unittest -v tests.test_auth` from part3.

## Task 3 — Authenticated resource access

Send the login token in the `Authorization: Bearer <token>` header.
Login and resource GET routes remain public. Task 4 restricts registration.

| Route under /api/v1 | Allowed writes |
| --- | --- |
| places/ | POST as the signed-in owner |
| places/{id} | PUT or DELETE by the owner |
| reviews/ | POST once per guest per place, never for one's own place |
| reviews/{id} | PUT or DELETE by the author |
| users/{id} | PUT your own first_name or last_name only |
| amenities/ and amenities/{id} | POST and PUT require admin access |

Omit owner_id and user_id when creating places and reviews. The access token
supplies the identity. Conflicting IDs, duplicate reviews and invalid fields
return 400. Missing or invalid credentials return 401. A different owner's
resource returns 403 for restricted writes. Missing resources return 404.
Deleting a place removes its reviews and preserves shared amenities.

Run `python -m unittest tests.test_access -v` and then
`python -m unittest discover -s tests` from part3 with the virtual environment active.

## Task 4 — Administrator access

Run `python run.py --admin` from part3 with the virtual environment active.
Use synthetic credentials. The prompt creates one administrator in this
local server process only. Restarting clears all in-memory data. The server
binds to localhost with debugging and reloading disabled in this mode.
Without --admin the server starts empty. There are no default credentials.

The server requires both a signed is_admin=true claim and an active admin
role in the repository. A demotion takes effect on the next request.
Promotion requires a fresh login. Missing credentials return 401, insufficient
privileges 403, and invalid fields or duplicate emails 400.

| Endpoint | Administrator permissions |
| --- | --- |
| POST /api/v1/users/ | Create a regular account |
| PUT /api/v1/users/{id} | Edit names, unique email and bcrypt-protected password |
| POST /api/v1/amenities/ | Create an amenity |
| PUT /api/v1/amenities/{id} | Rename an amenity |
| PUT or DELETE /api/v1/places/{id} | Manage any listing |
| PUT or DELETE /api/v1/reviews/{id} | Manage any review |

Regular users retain Task 3 profile and ownership permissions. Creation
uses the token identity for all roles. Review uniqueness and self-review
checks still apply. No API request can reassign ownership or grant a role.

Run `python -m unittest tests.test_admin -v` for administrator tests and
`python -m unittest discover -s tests` for the full suite.

## Task 5 — SQLAlchemy repository

From part3, install and check the dependencies in the existing environment.

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
python -m unittest tests.test_sqlalchemy_repository -v
python -m unittest discover -s tests
```

The SQLAlchemyRepository in app/persistence/repository.py implements
add, get, get_all, get_by_attribute, update and delete. It accepts a model
class and an optional session. Writes commit on success and roll back on
failure. Updates preserve the model's validation and bcrypt hashing.
Each write owns its transaction. Avoid mixing unrelated pending changes
in the same session.

HBnBFacade() now chooses SQLAlchemyRepository(User) for users. The other
three resources still use memory. The application factory temporarily
injects a separate InMemoryRepository for users when USER_REPOSITORY is
"memory" (the current default). This keeps the HTTP API usable before
mapping. Inspect the SQL configuration without performing any queries:

```python
from app import create_app
from app.persistence.repository import SQLAlchemyRepository

app = create_app({"USER_REPOSITORY": "sqlalchemy"})
assert isinstance(app.extensions["hbnb_facade"].user_repo, SQLAlchemyRepository)
assert "sqlalchemy" not in app.extensions
```

The extension in app/extensions.py is unbound. The default URI
sqlite:///hbnb.db would resolve inside the Flask instance directory.
No engine, tables or SQLite file are created in Task 5. Repository tests
simulate sessions, statements and mapper metadata. They do not establish
that data survives a process restart.

### Next task only

1. Map User with its primary key, unique normalized email, password hash
   and other persistent fields. Keep the existing validation methods.
2. Set the database URI before binding the shared db extension in the
   factory with db.init_app(app). Import mapped models before schema setup.
3. Prepare the schema once inside an application context. Use a separate
   temporary database for integration tests.
4. Select USER_REPOSITORY="sqlalchemy" for the mapped application. Exercise
   CRUD in an app context, reopen a session, and verify persistence,
   duplicate email handling, rollback and login after a password change.

References: [Flask-SQLAlchemy quick start](https://flask-sqlalchemy.palletsprojects.com/en/stable/quickstart/)
and [SQLAlchemy sessions](https://docs.sqlalchemy.org/en/20/orm/session_basics.html).
