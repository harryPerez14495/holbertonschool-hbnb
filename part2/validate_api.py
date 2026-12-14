"""Run unittest and real cURL requests against a fresh local HBnB instance."""
import io
import json
import logging
import platform
import re
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from threading import Thread

from jsonschema import Draft4Validator
from werkzeug.serving import make_server

from app import create_app


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


class LiveLog(io.StringIO):
    """Show progress in the terminal while retaining the report log."""

    def write(self, value):
        print(value, end="", flush=True)
        return super().write(value)


class Audit:
    """Check status, body, documented schemas and resource state over HTTP."""

    def __init__(self, base):
        self.base = base
        self.rows = []
        self.covered = set()
        self.documented = set()
        self.spec = {}

    def check(self, label, method, path, status, data=None, verify=None):
        row = [label, method, path, str(status), "—", "FAIL", ""]
        self.rows.append(row)
        print(f"cURL {len(self.rows)}: {method} {path}", flush=True)
        try:
            cmd = ["curl", "-q", "-sS", "--noproxy", "*", "--max-time", "10",
                   "-w", "\n%{http_code} %{content_type}", "-X", method]
            if data is not None:
                body = data if isinstance(data, str) else json.dumps(data)
                cmd += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
            else:
                body = ""
            raw = subprocess.check_output(cmd + [self.base + path], input=body.encode())
            content, meta = raw.rsplit(b"\n", 1)
            code, mime = meta.decode().split(" ", 1)
            row[4] = code
            require(int(code) == status, "Unexpected status")
            if path == "/api/v1/":
                require("text/html" in mime and b"swagger-ui" in content
                        and b"swagger.json" in content, "Swagger UI unavailable")
                result = None
            else:
                require("application/json" in mime, "Expected JSON")
                result = json.loads(content)
                if path == "/swagger.json":
                    self.spec = result
                    require(result["swagger"] == "2.0", "Unexpected Swagger version")
                    self.documented = {(m.upper(), route, str(c))
                        for route, ops in result["paths"].items()
                        for m, op in ops.items() if m in ("post", "put", "get", "delete")
                        for c in op["responses"]}
                else:
                    self.contract(method, path, code, result, data, row)
                    require(not re.search(rb'"(?:password|_password_hash|is_admin)"\s*:',
                                          content), "Private data in body")
                    if status in (400, 404):
                        require(bool(result.get("error")), "Missing error message")
            if verify:
                require(verify(result), "Body or state mismatch")
            row[5] = "PASS"
            return result
        except Exception as exc:
            row[6] = str(exc).splitlines()[0][:140] or type(exc).__name__
            print("FAIL", label, row[6], file=sys.stderr)
            return None

    def contract(self, method, path, code, result, data, row):
        for route, ops in self.spec["paths"].items():
            pattern = re.sub(r"\{[^}]+\}", "[^/]+", route)
            if re.fullmatch(pattern, path):
                break
        else:
            raise AssertionError("Path absent from Swagger")
        row[2] = route
        if code == "405":
            require(method.lower() not in ops, "Forbidden operation advertised")
            return
        op = ops[method.lower()]
        model = op["responses"][code]["schema"]
        defs = self.spec["definitions"]
        Draft4Validator(dict(model, definitions=defs)).validate(result)
        if code.startswith("2") and method in ("POST", "PUT"):
            schema = next(p["schema"] for p in op["parameters"] if p["in"] == "body")
            Draft4Validator(dict(schema, definitions=defs)).validate(data)
        self.covered.add((method, route, code))

    def run(self):
        call = self.check
        call("Swagger UI and schema link", "GET", "/api/v1/", 200)
        call("Machine-readable Swagger 2.0", "GET", "/swagger.json", 200)
        users, amenities, places, reviews = [
            "/api/v1/" + name + "/" for name in ("users", "amenities", "places", "reviews")]
        for url in (users, amenities, places, reviews):
            call("Empty collection", "GET", url, 200, verify=lambda x: x == [])
            call("Malformed JSON", "POST", url, 400, "{")
            call("Missing record", "GET", url + "missing", 404)
        for url, change in [(users, {"first_name": "Eva"}), (amenities, {"name": "Pool"}),
                            (places, {"price": 20}), (reviews, {"rating": 4})]:
            call("Missing update target, valid body", "PUT", url + "missing", 404, change)
        user = dict(first_name="Ana", last_name="Díaz", email="ana@example.org")
        for reason, patch in [("Blank first name", {"first_name": " "}),
                              ("51-character surname", {"last_name": "a"*51}),
                              ("Malformed email", {"email": "bad"}),
                              ("Admin flag", {"is_admin": True}),
                              ("Blank registration password", {"password": ""})]:
            call(reason, "POST", users, 400, dict(user, **patch))
        owner = call("Register owner, private fields omitted", "POST", users, 201,
                     dict(user, password="example-only"),
                     lambda x: set(x) == set(user) | {"id"} and x["id"])
        guest = call("Register guest", "POST", users, 201,
                     dict(user, first_name="Luz", email="luz@example.org"))
        call("Duplicate normalized email", "POST", users, 400,
             dict(user, email="ANA@example.org"))
        uid = users + owner["id"]
        call("Empty update object", "PUT", uid, 400, {})
        call("Read owner", "GET", uid, 200, verify=lambda x: x == owner)
        call("Reject email conflict", "PUT", uid, 400, {"email": guest["email"]})
        call("Rename owner", "PUT", uid, 200, {"first_name": "Eva"},
             lambda x: x == dict(owner, first_name="Eva"))
        call("User deletion disabled", "DELETE", uid, 405)
        for label, value in [("Blank name", " "), ("Name too long", "x"*51),
                             ("Numeric name", 5)]:
            call(label, "POST", amenities, 400, {"name": value})
        wifi = call("Create Wi-Fi", "POST", amenities, 201, {"name": "Wi-Fi"})
        aid = amenities + wifi["id"]
        call("Read amenity", "GET", aid, 200, verify=lambda x: x == wifi)
        call("Reject ID overwrite", "PUT", aid, 400, {"id": "abc"})
        call("Rename amenity", "PUT", aid, 200, {"name": "Fiber"},
             lambda x: x == dict(wifi, name="Fiber"))
        call("Amenity deletion disabled", "DELETE", aid, 405)
        home = dict(title="Casa", price=95, latitude=18, longitude=-66,
                    owner_id=owner["id"], amenities=[wifi["id"]])
        for label, key, value in [
            ("Blank title", "title", ""), ("Title too long", "title", "a"*101),
            ("Null description", "description", None), ("Zero price", "price", 0),
            ("Negative price", "price", -5), ("Boolean price", "price", True),
            ("Latitude above 90", "latitude", 91), ("Longitude below -180", "longitude", -181),
            ("Unknown owner", "owner_id", "missing"),
            ("Unknown amenity", "amenities", ["missing"]),
            ("Duplicate amenity", "amenities", [wifi["id"]]*2)]:
            call(label, "POST", places, 400, dict(home, **{key: value}))
        place = call("Omitted description becomes empty text", "POST", places, 201,
                     home, lambda x: x["description"] == "" and x["reviews"] == [])
        pid = places + place["id"]
        nested = pid + "/reviews"
        call("Public owner and amenity", "GET", pid, 200,
             verify=lambda x: x["owner"]["first_name"] == "Eva"
             and x["amenities"] == [dict(wifi, name="Fiber")])
        call("Invalid edit with changed title", "PUT", pid, 400, {"price": -1, "title": "New"})
        call("Previous listing preserved", "GET", pid, 200, verify=lambda x: x == place)
        call("Inclusive coordinate limits", "PUT", pid, 200,
             {"latitude": -90, "longitude": 180},
             lambda x: x["latitude"] == -90 and x["longitude"] == 180)
        call("Place deletion disabled", "DELETE", pid, 405)
        call("Unknown place collection", "GET", places+"missing/reviews", 404)
        review = dict(text="Excelente", rating=5, user_id=guest["id"], place_id=place["id"])
        for label, key, value in [("Blank review", "text", " "),
                                  ("Rating below 1", "rating", 0),
                                  ("Rating above 5", "rating", 6),
                                  ("Fractional rating", "rating", 2.5),
                                  ("Unknown author", "user_id", "missing"),
                                  ("Unknown listing", "place_id", "missing")]:
            call(label, "POST", reviews, 400, dict(review, **{key: value}))
        entry = call("Create review", "POST", reviews, 201, review)
        rid = reviews + entry["id"]
        call("Read review", "GET", rid, 200, verify=lambda x: x == entry)
        call("Prevent reassignment", "PUT", rid, 400, {"user_id": owner["id"], "rating": 3})
        updated = dict(entry, rating=1)
        call("Change rating to 1", "PUT", rid, 200, {"rating": 1}, lambda x: x == updated)
        call("Filter by place", "GET", nested, 200, verify=lambda x: x == [updated])
        call("Place embeds update", "GET", pid, 200, verify=lambda x: x["reviews"] == [updated])
        for url, count in [(users, 2), (amenities, 1), (places, 1), (reviews, 1)]:
            call("Populated collection", "GET", url, 200, verify=lambda x: len(x) == count)
        call("Remove review", "DELETE", rid, 200, verify=lambda x: bool(x["message"]))
        call("Already deleted", "DELETE", rid, 404)
        call("Deleted review cannot be read", "GET", rid, 404)
        call("Place retained without review", "GET", pid, 200, verify=lambda x: x["reviews"] == [])
        call("Empty after removal", "GET", nested, 200, verify=lambda x: x == [])


def main():
    """Generate the report even if an HTTP check fails."""
    if not Path("tests/test_setup.py").is_file():
        sys.exit("Run from part2")
    curl = subprocess.check_output(["curl", "-q", "--version"], text=True).split()[1]
    suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
    stream = LiveLog()
    tests = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    print("Validando por HTTP con cURL...", flush=True)
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = make_server("127.0.0.1", 0, create_app("testing"))
    Thread(target=server.serve_forever, daemon=True).start()
    audit = Audit(f"http://127.0.0.1:{server.server_port}")
    stopped = ""
    try:
        audit.run()
    except Exception as exc:
        stopped = f"Stopped early: {type(exc).__name__} {exc}"
    finally:
        server.shutdown()
        server.server_close()
    failed = sum(r[5] != "PASS" for r in audit.rows)
    total = len(audit.rows)
    rejected = sum(r[3].startswith("4") and r[5] == "PASS" for r in audit.rows)
    ops = {(m, p) for m, p, _ in audit.documented}
    missing = sorted(audit.documented - audit.covered)
    good = (tests.wasSuccessful() and not tests.skipped and tests.testsRun >= 94
            and not failed and not stopped and not missing and len(ops) >= 18)
    outcome = "PASS" if good else "FAIL"
    report = [
        "# HBnB · Part 2 · Testing and validation", "",
        f"**{outcome}** · {datetime.now(timezone.utc).isoformat(timespec='seconds')}", "",
        "| Check | Result |", "|---|---|",
        f"| unittest | {tests.testsRun} run, {len(tests.failures)} failures, "
        f"{len(tests.errors)} errors, {len(tests.skipped)} skipped |",
        f"| cURL | {total-failed}/{total} passed, {failed} failed |",
        f"| Expected client errors handled correctly | {rejected} |",
        f"| Swagger | {len(ops)} operations across {len(audit.spec.get('paths', {}))} paths |",
        f"| Documented operation/status combinations exercised | {len(audit.covered)}/{len(audit.documented)} |",
        "", "## Method", "",
        f"Python {platform.python_version()}, Flask {version('Flask')}, "
        f"Flask-RESTX {version('flask-restx')}, cURL {curl}.",
        "Run `.venv/bin/python validate_api.py` from part2. The runner starts a fresh "
        "in-memory server on a temporary loopback port and closes it after testing. "
        "All HTTP observations use cURL. The script checks response status and content "
        "type, validates JSON against Swagger schemas with Draft 4, checks valid request "
        "schemas and follows linked resources through updates and deletion. A 405 is "
        "checked against the absence of the method. Empty and populated lists are tested.",
        "", "Tests use synthetic records. IDs in the table are path placeholders. "
        "The data disappears when the server stops. The scope excludes authentication, "
        "durable storage, load testing and Holberton's manual QA approval.",
        "", "## Findings from development and regression checks", "",
        "- Before Task 6, a place created without a description returned JSON null. "
        "The published string schema rejected it. The API now returns empty text for "
        "an omitted description and rejects explicitly supplied nonstrings with 400.",
        "- An initial missing-user PUT probe sent an empty object and got 400 instead "
        "of 404. The test combined two invalid inputs. Separate probes now use an "
        "existing user for the empty body and a valid edit for a missing user.",
        "- Expected 400, 404 and 405 responses count as passing only when the check "
        "observes the intended rejection. Unexpected results are marked FAIL below.",
        "", "## Separate development browser check", "",
        "In Chromium, all four Swagger UI sections expanded to 18 operations. "
        "Using Try it out and Execute on GET /api/v1/users/ returned HTTP 200 and [] "
        "on a fresh server. This initial browser check is separate from the repeatable cURL run.",
        "", "## HTTP evidence", "",
        "| # | Case | Method and path | Expected | Actual | Result |",
        "|---:|---|---|---:|---:|---|",
    ]
    for i, (label, method, path, expected, actual, status, note) in enumerate(audit.rows, 1):
        report.append(f"| {i} | {label} | `{method} {path}` | {expected} | {actual} | {status} {note} |")
    if missing or stopped:
        report.extend(["", "## Unverified checks", "", stopped, str(missing)])
    report.extend(["", "## Manual reproduction", "",
                   "In a second terminal, follow the Task 2–5 cURL examples in README.md "
                   "against the same local server. Open /api/v1/ and compare a place "
                   "before and after DELETE on its review. Confirm the owner and amenities "
                   "remain, and GET on the deleted review returns 404.",
                   "", "## unittest output", "", "```text", stream.getvalue().strip(), "```", ""])
    Path("TEST_REPORT.md").write_text("\n".join(report), encoding="utf-8")
    if audit.spec:
        Path("swagger.json").write_text(json.dumps(audit.spec, indent=2, sort_keys=True)
                                        + "\n", encoding="utf-8")
    print("\n".join(report[:11]))
    if not good:
        sys.exit("Validation failed. See TEST_REPORT.md")


if __name__ == "__main__":
    main()
