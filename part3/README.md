# HBnB · Part 3 · Tasks 0–10

[Database diagram](#database-diagram) · [Open the SVG](docs/hbnb-er.svg) · [Mermaid source](docs/hbnb-er.mmd)

The application factory in `app/__init__.py` loads configuration before
initializing the facade and registering Flask-RESTX namespaces. Each app has
a separate configuration. All four entities persist in SQLite by default. The API retains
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
server on loopback with synthetic records. Production requires an externally
managed schema. Development creates missing tables on startup.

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
Accounts created before Task 6 were temporary and cannot be recovered from memory.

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

Without that variable a restart invalidates local tokens. Log in again with
the saved account. Keep credentials and keys out of Git.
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
Use synthetic credentials. Create the administrator only on the first run.
For later sessions use `python run.py` with the same database. The server
does not promote or reset an account with a duplicate address.

The server requires both a signed is_admin=true claim and an active admin
role in the repository. A demotion takes effect on the next request.
Promotion requires a fresh login. Missing credentials return 401, insufficient
privileges 403, and invalid fields or duplicate emails 400.

| Endpoint | Administrator permissions |
| --- | --- |
| POST /api/v1/users/ | Create a regular account |
| PUT /api/v1/users/{id} | Edit names, unique email and bcrypt-protected password |
| DELETE /api/v1/users/{id} | Delete another unlinked account |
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

## Task 6 — Persistent users

The abstract BaseModel supplies a UUID primary key and UTC creation and
update timestamps. User maps to the users table. Names are validated, email
is normalized and unique, is_admin defaults to false and password contains
only a salted bcrypt hash. The HTTP response uses an explicit allowlist.

UserRepository extends SQLAlchemyRepository. The facade delegates user
CRUD and email lookups to it. The factory binds db after loading config.
Development uses sqlite:///hbnb.db relative to Flask's instance folder.
To change the file, set DATABASE_URL before starting the process.
Testing uses a separate SQLite database. The optional memory adapter
remains available via USER_REPOSITORY="memory" for isolated unit tests.

### Verify locally

From part3 with the virtual environment active, run the following.

```bash
python -m unittest tests.test_user_persistence -v
python -m unittest discover -s tests
python run.py --admin
```

Use a synthetic email and a unique test password. In Swagger at
http://127.0.0.1:5000/api/v1/ log in through POST /api/v1/auth/login.
Authorize with Bearer followed by the returned token. Use POST /api/v1/users/
to add a second account. Stop the server with Ctrl+C and start it again
with `python run.py`. Log in again with the second account. The same
user ID should be visible in GET /api/v1/auth/protected.

Administrators can edit another account or delete it via DELETE
/api/v1/users/{id}. Self-deletion and accounts with places or reviews
return 409. A deleted user's JWT is rejected on the next protected request.
Duplicate emails return 400. A failed write rolls back the transaction.

Keep the instance directory and database files out of Git.

## Task 7 — Scalar persistence for places, reviews and amenities

Each model extends BaseModel and inherits id, created_at and updated_at.
The facade uses a SQLAlchemyRepository for each of the three new tables.

| Table | Additional stored columns | Validation |
| --- | --- | --- |
| places | title, description, price, latitude, longitude | Title up to 100 characters, optional description, positive price and valid coordinates |
| reviews | text, rating | Nonblank text and an integer from 1 to 5 |
| amenities | name | Nonblank name up to 50 characters |

The facade provides create, get, get_all, update and delete operations for
each entity. Use delete_amenity at the service layer. The existing HTTP
contract for amenities still exposes GET, POST and PUT only.

## Task 8 — Persistent relationships

The SQLAlchemy models use explicit back_populates on both sides of each
relationship. The facade now reads these collections from the database.

| Parent collection | Reverse attribute | Database key |
| --- | --- | --- |
| User.places | Place.owner | places.owner_id |
| User.reviews | Review.user | reviews.user_id |
| Place.reviews | Review.place | reviews.place_id |
| Place.amenities | Amenity.places | place_amenity(place_id, amenity_id) |

Each place has one owner. Each review requires a place and an author.
The database enforces unique author/place pairs and a composite primary
key for amenity assignments. The API still verifies the JWT, checks
ownership and prevents self-reviews. Removing a place deletes its reviews
and amenity assignments. Shared amenities and users survive. Removing an
amenity only removes the feature and its assignments. Linked users are
protected against deletion. SQLite foreign keys are enabled on each connection.

### Upgrading a development SQLite database

Before starting the server, stop previous instances and back up any local
data you wish to retain independently. On first development startup the
factory detects the Task 7 tables. Those rows have no stored owner, author
or place identifiers. The upgrade keeps users and amenities active, renames
the original tables to task7_places and task7_reviews, and creates empty
active places, reviews and place_amenity tables in one transaction.
The archived rows are available through SQLite but are absent from API
results. Restore them to active use only with verified ownership and review
references. The upgrade does not infer links or overwrite an existing archive.
Fresh databases use only the five active tables. Production schema management
remains separate.

### Verification from part3

```bash
source .venv/bin/activate
python -m unittest tests.test_relationships -v
python -m unittest discover -s tests
```

Tests use disposable databases. Start the development server with
`python run.py`, or use `python run.py --admin` to create a new administrator.
With a valid place ID and user ID, the following calls work in an application
context, including after restarting with the same database.

```python
from app import create_app
from app.services import facade

app = create_app()
with app.app_context():
    for user in facade.get_all_users():
        for place in facade.get_places_by_user(user.id):
            print(place.title, [a.name for a in place.amenities])
            for review in facade.get_reviews_by_place(place.id):
                print(review.user.first_name, review.rating)
```

## Task 9 — Standalone SQL schema, seed and CRUD

Run these commands from part3 with the virtual environment active.

```bash
python sql/demo.py
python -m unittest tests.test_sql_scripts -v
python -m unittest discover -s tests
```

The standard-library runner builds instance/task9-demo.sqlite separately
from the development database. It leaves an existing file untouched.
No ORM is involved in building or seeding this database. To run the SQL
directly with the SQLite CLI, choose a fresh local practice file.

```bash
sqlite3 -bail practice.sqlite < sql/schema.sql
sqlite3 -bail practice.sqlite < sql/seed.sql
sqlite3 -bail practice.sqlite < sql/test_crud.sql
sqlite3 practice.sqlite 'SELECT first_name, last_name, email, is_admin FROM users; SELECT name FROM amenities;'
```

- schema.sql defines users, places, reviews, amenities and place_amenity.
  Enable PRAGMA foreign_keys = ON on each new SQLite connection.
  The standalone schema also requires unique amenity names.
- seed.sql inserts Admin HBnB and three named amenities with fixed UUIDs.
  Repeating the script skips the same IDs and does not reset credentials.
- test_crud.sql uses temporary sample records, checks the joined data
  after updates, verifies delete cascades and rolls back the transaction.

Only use the fixture admin@hbnb.io with password admin1234 in an isolated
local demo. The stored credential is a cost-12 bcrypt hash. Never load
these public credentials into a shared or production database. To try
the demo API on loopback without changing the default database, run:

```bash
DATABASE_URL=sqlite:///task9-demo.sqlite HBNB_CONFIG=production python run.py
```

The tests compare the raw SQL tables and foreign keys with ORM metadata,
exercise CRUD, validate constraints and log in through the API with
automatic schema creation disabled.

## Database diagram

Task 10 · Entity relationships

This diagram follows the five active tables in [schema.sql](sql/schema.sql).
[Open the full-size SVG](docs/hbnb-er.svg) or
[edit the Mermaid source](docs/hbnb-er.mmd).

```mermaid
erDiagram
    users ||..o{ places : owns
    users ||..o{ reviews : writes
    places ||..o{ reviews : receives
    places ||--o{ place_amenity : offers
    amenities ||--o{ place_amenity : "appears in"

    users {
        VARCHAR(36) id PK
        VARCHAR(50) first_name
        VARCHAR(50) last_name
        VARCHAR(254) email UK
        VARCHAR(128) password "bcrypt hash"
        BOOLEAN is_admin
        DATETIME created_at
        DATETIME updated_at
    }

    places {
        VARCHAR(36) id PK
        VARCHAR(100) title
        TEXT description "optional"
        FLOAT price
        FLOAT latitude
        FLOAT longitude
        VARCHAR(36) owner_id FK "users.id"
        DATETIME created_at
        DATETIME updated_at
    }

    reviews {
        VARCHAR(36) id PK
        TEXT text
        INTEGER rating "1 to 5"
        VARCHAR(36) user_id FK "users.id"
        VARCHAR(36) place_id FK "places.id"
        DATETIME created_at
        DATETIME updated_at
    }

    amenities {
        VARCHAR(36) id PK
        VARCHAR(50) name UK
        DATETIME created_at
        DATETIME updated_at
    }

    place_amenity {
        VARCHAR(36) place_id PK, FK "places.id"
        VARCHAR(36) amenity_id PK, FK "amenities.id"
    }
```

### Reading the diagram

Two bars indicate exactly one parent. The circle and crow's foot indicate
zero or more children. A dashed line means the child has an independent
primary key. A solid line means the parent's key forms part of the child's
primary key. PK, FK and UK denote primary, foreign and unique keys.

- A user can own many places and write many reviews. Each place has one
  owner. Every review has one author and refers to one place.
- A place can receive many reviews. The pair `(user_id, place_id)` must be
  unique in `reviews`, so one user can review a particular place only once.
- A place can offer many amenities, and an amenity can be shared by many
  places. Each row in `place_amenity` links one of each. Its two foreign
  keys form a composite primary key that prevents duplicate assignments.

Deleting a place removes its reviews and amenity assignments. Shared
amenities remain available. A user with places or reviews cannot be deleted.
Both the SQL script and ORM require unique amenity names. On startup,
development SQLite databases receive a unique index if needed. If names
repeat, startup stops and the schema transaction rolls back. Back up the
database and review the affected rows before renaming any amenities.
Use this read-only query to identify duplicates.

```sql
SELECT name, count(*) FROM amenities GROUP BY name HAVING count(*) > 1;
```

For existing production databases, manage the migration separately.

### Updating the documentation

Edit the .mmd file and copy its contents into the Mermaid block above.
Render the source with Mermaid Live Editor or Mermaid CLI and export the
SVG to docs/hbnb-er.svg. The current export uses Mermaid 11.12.0 with
a title, key legend and native SVG text for portability. From part3 run
`python -m unittest tests.test_diagram -v` to compare the diagram with SQL.
