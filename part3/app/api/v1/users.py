"""Expose the public HBnB user profile through Flask-RESTX."""
from flask import g, request
from flask_jwt_extended import get_jwt_identity
from flask_restx import Namespace, Resource, fields

from app.services import facade
from .access import authenticated

api = Namespace("users", description="Register, list and update users")
profile = {
    "first_name": fields.String(required=True, min_length=1, max_length=50),
    "last_name": fields.String(required=True, min_length=1, max_length=50),
    "email": fields.String(required=True, max_length=254, example="ana@example.org"),
}
user_model = api.model("User", dict(profile, id=fields.String(required=True)))
registration = api.model("UserRegistration", dict(
    profile, password=fields.String(
        required=True, description="Required at signup. Up to 72 UTF-8 bytes.",
        min_length=1, max_length=72)))
changes = api.model("UserUpdate", {
    "email": fields.String(description="Administrators only"),
    "password": fields.String(format="password", description="Administrators only"),
    "first_name": fields.String(min_length=1, max_length=50),
    "last_name": fields.String(min_length=1, max_length=50),
})
error_model = api.model("UserError", {"error": fields.String(required=True)})


def public_user(user):
    """Return only the explicitly allowed profile fields."""
    return {"id": user.id, "first_name": user.first_name,
            "last_name": user.last_name, "email": user.email}


def payload(create=False):
    """Reject malformed JSON, extra keys and incomplete registrations."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        raise ValueError("Expected a non-empty JSON object")
    allowed = set(profile) if create else {"first_name", "last_name"}
    if create:
        allowed.add("password")
        if not allowed.issubset(data):
            raise ValueError("first_name, last_name, email and password are required")
    elif g.is_admin:
        allowed.update({"email", "password"})
    if set(data) - allowed:
        raise ValueError("Unsupported field")
    if any(not isinstance(v, str) or not v.strip() for v in data.values()):
        raise ValueError("Expected non-empty strings")
    return data


@api.route("/", strict_slashes=False)
class UserList(Resource):
    """Manage the collection of users."""

    @api.response(200, "Users", [user_model])
    def get(self):
        """List all public profiles, or an empty array."""
        return [public_user(u) for u in facade.get_all_users()], 200

    @api.expect(registration, validate=False)
    @api.response(201, "User created", user_model)
    @api.response(400, "Invalid registration or duplicate email", error_model)
    @authenticated(api, admin_only=True)
    def post(self):
        """Create a user with a unique email address."""
        try:
            user = facade.create_user(payload(create=True))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return public_user(user), 201


@api.route("/<string:user_id>", strict_slashes=False)
@api.param("user_id", "User UUID")
@api.response(404, "User not found", error_model)
class UserResource(Resource):
    """Read or update a single profile by identifier."""

    @api.response(200, "User details", user_model)
    def get(self, user_id):
        """Return one public user profile."""
        user = facade.get_user(user_id)
        if user is None:
            return {"error": "User not found"}, 404
        return public_user(user), 200

    @api.expect(changes, validate=False)
    @api.response(200, "Updated profile", user_model)
    @api.response(400, "Invalid profile or duplicate email", error_model)
    @authenticated(api, "user")
    def put(self, user_id):
        """Edit your name. Admins may edit any name, email or password."""
        try:
            user = facade.update_user(user_id, payload())
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if user is None:
            return {"error": "User not found"}, 404
        return public_user(user), 200

    @api.response(200, "User deleted")
    @api.response(409, "Account is linked to other resources or is your own")
    @authenticated(api, "user", admin_only=True)
    def delete(self, user_id):
        """Administrators may remove another unlinked account."""
        if user_id == get_jwt_identity():
            return {"error": "Cannot delete your own account"}, 409
        try:
            if not facade.delete_user(user_id):
                return {"error": "User not found"}, 404
        except ValueError as exc:
            return {"error": str(exc)}, 409
        return {"message": "User deleted"}, 200
