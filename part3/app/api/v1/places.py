"""Manage place listings through the HBnB service facade."""
from flask import request
from flask_restx import Namespace, Resource, fields

from app.services import facade
from .access import authenticated, signed_payload
from .reviews import review_model, serialize_review

api = Namespace("places", description="Create, browse and edit places")


def listing_fields(required):
    """Document common scalar fields for create, update and response."""
    return {
        "title": fields.String(required=required, min_length=1, max_length=100),
        "description": fields.String(description="Optional. Defaults to empty text."),
        "price": fields.Float(required=required, description="Positive price"),
        "latitude": fields.Float(required=required, min=-90, max=90),
        "longitude": fields.Float(required=required, min=-180, max=180),
        "owner_id": fields.String(required=required,
                                  description="Existing user ID, fixed on creation"),
    }


def input_fields(required):
    """Accept amenity IDs in writes and resolve their details on reads."""
    editable = listing_fields(required)
    del editable["owner_id"]
    return dict(editable, amenities=fields.List(
        fields.String, description="Distinct amenity IDs. [] clears all links."))


create_model = api.model("PlaceCreate", input_fields(True))
update_model = api.model("PlaceUpdate", input_fields(False))
owner_model = api.model("PlaceOwner", {
    "id": fields.String(), "first_name": fields.String(),
    "last_name": fields.String(),
})
feature = api.model("PlaceAmenity", {
    "id": fields.String(), "name": fields.String(),
})
output = api.model("Place", dict(
    listing_fields(True), id=fields.String(required=True),
    owner=fields.Nested(owner_model), amenities=fields.List(fields.Nested(feature)),
    reviews=fields.List(fields.Nested(review_model))))
error = api.model("PlaceError", {"error": fields.String(required=True)})


def serialize(place):
    """Expose public owner details and linked amenities and reviews."""
    owner = facade.get_user(place.owner_id) if place.owner_id else None
    amenities = facade.get_place_amenities(place)
    reviews = facade.get_reviews_by_place(place.id)
    return {
        "id": place.id, "title": place.title, "description": place.description or "",
        "price": place.price, "latitude": place.latitude,
        "longitude": place.longitude, "owner_id": place.owner_id,
        "owner": None if owner is None else {
            "id": owner.id, "first_name": owner.first_name,
            "last_name": owner.last_name,
        },
        "reviews": [serialize_review(r) for r in reviews],
        "amenities": [{"id": a.id, "name": a.name} for a in amenities],
    }


@api.route("/", strict_slashes=False)
class PlaceList(Resource):
    """Manage the collection of places."""

    @api.response(200, "All listings", [output])
    def get(self):
        """List places with public owner and amenity details."""
        return [serialize(p) for p in facade.get_all_places()], 200

    @api.expect(create_model, validate=False)
    @api.response(201, "Place created", output)
    @api.response(400, "Invalid listing or reference", error)
    @authenticated(api)
    def post(self):
        """Create a place for an existing owner."""
        try:
            place = facade.create_place(signed_payload("owner_id"))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return serialize(place), 201


@api.route("/<string:place_id>", strict_slashes=False)
@api.param("place_id", "Place UUID")
@api.response(404, "Place not found", error)
class PlaceResource(Resource):
    """Retrieve or update one place."""

    @api.response(200, "Listing details", output)
    def get(self, place_id):
        """Retrieve a listing by ID."""
        place = facade.get_place(place_id)
        if place is None:
            return {"error": "Place not found"}, 404
        return serialize(place), 200

    @api.expect(update_model, validate=False)
    @api.response(200, "Updated listing", output)
    @api.response(400, "Invalid listing or reference", error)
    @authenticated(api, "place")
    def put(self, place_id):
        """Update supplied attributes while preserving omitted values."""
        try:
            place = facade.update_place(place_id, request.get_json(silent=True))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if place is None:
            return {"error": "Place not found"}, 404
        return serialize(place), 200

    @api.response(200, "Listing and associated reviews deleted")
    @authenticated(api, "place")
    def delete(self, place_id):
        """Remove this listing and detach its relationships."""
        if not facade.delete_place(place_id):
            return {"error": "Place not found"}, 404
        return {"message": "Place deleted successfully"}, 200


@api.route("/<string:place_id>/reviews", strict_slashes=False)
@api.param("place_id", "Place UUID")
class PlaceReviews(Resource):
    """Expose the reviews for a single place."""

    @api.response(200, "Reviews for the place", [review_model])
    @api.response(404, "Place not found", error)
    def get(self, place_id):
        """Return an empty array for a place with no reviews."""
        reviews = facade.get_reviews_by_place(place_id)
        if reviews is None:
            return {"error": "Place not found"}, 404
        return [serialize_review(review) for review in reviews], 200
