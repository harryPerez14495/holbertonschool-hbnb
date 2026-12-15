"""Enforce access-token and ownership rules for resource writes."""
from functools import wraps

from flask import g, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from app.services import facade


def authenticated(api, resource=None, *, admin_only=False):
    """Check the current account and, when specified, its resource link."""
    def decorate(view):
        @wraps(view)
        @jwt_required()
        def checked(*args, **kwargs):
            actor = get_jwt_identity()
            account = facade.get_user(actor) if isinstance(actor, str) else None
            if account is None:
                return {"error": "Unknown account"}, 401
            g.is_admin = (account.is_admin is True and
                          get_jwt().get("is_admin") is True)
            if admin_only and not g.is_admin:
                return {"error": "Admin privileges required"}, 403
            if resource:
                lookup, field = {
                    "place": (facade.get_place, "owner_id"),
                    "review": (facade.get_review, "user_id"),
                    "user": (facade.get_user, "id"),
                }[resource]
                item = lookup(kwargs[resource + "_id"])
                if item is None:
                    return {"error": resource.capitalize() + " not found"}, 404
                if not g.is_admin and getattr(item, field) != actor:
                    return {"error": "Unauthorized action"}, 403
            return view(*args, **kwargs)

        api.doc(security="Bearer")(checked)
        api.response(401, "Valid access token required")(checked)
        if resource or admin_only:
            api.response(403, "Unauthorized action")(checked)
        return checked
    return decorate


def signed_payload(field):
    """Assign the verified identity and reject conflicting client IDs."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    actor = get_jwt_identity()
    if field in data and data[field] != actor:
        raise ValueError("Identity must match the authenticated user")
    return {**data, field: actor}
