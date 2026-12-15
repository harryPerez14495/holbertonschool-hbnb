"""Create, list, retrieve and rename HBnB amenities."""
from flask import request
from flask_restx import Namespace, Resource, fields

from app.services import facade
from .access import authenticated

api = Namespace("amenities", description="Manage amenities")
amenity_model = api.model("AmenityInput", {
    "name": fields.String(required=True, min_length=1, max_length=50,
                          example="Wi-Fi"),
})
output = api.inherit("Amenity", amenity_model, {
    "id": fields.String(required=True, description="Amenity UUID"),
})
error = api.model("AmenityError", {"error": fields.String(required=True)})


def serialize(amenity):
    """Expose the identifier and name without recursive place links."""
    return {"id": amenity.id, "name": amenity.name}


@api.route("/", strict_slashes=False)
class AmenityList(Resource):
    """Handle the collection of amenities."""

    @api.response(200, "All amenities", [output])
    def get(self):
        """Return all amenities, including an empty list when appropriate."""
        return [serialize(item) for item in facade.get_all_amenities()], 200

    @api.expect(amenity_model, validate=False)
    @api.response(201, "Amenity created", output)
    @api.response(400, "Invalid amenity", error)
    @authenticated(api, admin_only=True)
    def post(self):
        """Create an amenity from its name."""
        try:
            item = facade.create_amenity(request.get_json(silent=True))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return serialize(item), 201


@api.route("/<string:amenity_id>", strict_slashes=False)
@api.param("amenity_id", "Amenity UUID")
@api.response(404, "Amenity not found", error)
class AmenityResource(Resource):
    """Handle one amenity by its identifier."""

    @api.response(200, "Amenity details", output)
    def get(self, amenity_id):
        """Retrieve a single amenity."""
        item = facade.get_amenity(amenity_id)
        if item is None:
            return {"error": "Amenity not found"}, 404
        return serialize(item), 200

    @api.expect(amenity_model, validate=False)
    @api.response(200, "Amenity updated", output)
    @api.response(400, "Invalid amenity", error)
    @authenticated(api, admin_only=True)
    def put(self, amenity_id):
        """Rename an amenity while preserving its identity and links."""
        try:
            item = facade.update_amenity(amenity_id, request.get_json(silent=True))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if item is None:
            return {"error": "Amenity not found"}, 404
        return serialize(item), 200
