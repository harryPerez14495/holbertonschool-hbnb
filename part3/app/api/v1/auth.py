"""Authenticate HBnB users and demonstrate access to a protected resource."""
from flask import request
from flask_jwt_extended import (
    create_access_token, get_jwt, get_jwt_identity, jwt_required,
)
from flask_restx import Namespace, Resource, fields

from app.services import facade

api = Namespace("auth", description="Login and access token verification")
credentials = api.model("Login", {
    "email": fields.String(required=True),
    "password": fields.String(required=True, format="password"),
})
token_response = api.model("AccessToken", {
    "access_token": fields.String(required=True),
})
identity = api.model("AuthenticatedIdentity", {
    "user_id": fields.String(),
    "is_admin": fields.Boolean(),
    "message": fields.String(),
})


@api.route("/login", strict_slashes=False)
class Login(Resource):
    """Validate credentials against the stored bcrypt hash."""

    @api.expect(credentials, validate=False)
    @api.response(200, "Login successful", token_response)
    @api.response(400, "Expected email and password")
    @api.response(401, "Invalid credentials")
    def post(self):
        """Issue a short-lived access token for a registered user."""
        data = request.get_json(silent=True)
        if (not isinstance(data, dict) or set(data) != {"email", "password"}
                or not all(isinstance(v, str) and v.strip()
                           for v in data.values())):
            return {"error": "Email and password required"}, 400
        try:
            user = facade.get_user_by_email(data["email"])
        except ValueError:
            user = None
        if user is None or not user.verify_password(data["password"]):
            return {"error": "Invalid credentials"}, 401
        token = create_access_token(
            identity=user.id, additional_claims={"is_admin": user.is_admin}
        )
        return {"access_token": token}, 200, {"Cache-Control": "no-store"}


@api.route("/protected", strict_slashes=False)
class ProtectedResource(Resource):
    """Demonstrate signed identity and role claims."""

    @api.doc(security="Bearer")
    @api.response(200, "Authenticated user", identity)
    @api.response(401, "Missing, expired or invalid access token")
    @jwt_required()
    def get(self):
        """Return only public identity information from the verified token."""
        user_id = get_jwt_identity()
        role = get_jwt().get("is_admin")
        account = facade.get_user(user_id) if isinstance(user_id, str) else None
        if not isinstance(role, bool) or account is None:
            return {"error": "Unknown user"}, 401
        return {"message": f"Hello, user {user_id}", "user_id": user_id,
                "is_admin": role and account.is_admin}, 200
