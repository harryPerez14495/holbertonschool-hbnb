"""Manage reviews through the application facade."""
from flask import request
from flask_restx import Namespace, Resource, fields

from app.services import facade
from .access import authenticated, signed_payload

api = Namespace("reviews", description="Create, read, edit and delete reviews")
new_review = api.model("ReviewCreate", {
    "text": fields.String(required=True, min_length=1),
    "rating": fields.Integer(required=True, min=1, max=5),
    "place_id": fields.String(required=True, description="Existing place UUID"),
})
changes = api.model("ReviewUpdate", {
    "text": fields.String(min_length=1),
    "rating": fields.Integer(min=1, max=5),
})
review_model = api.inherit("Review", new_review, {
    "id": fields.String(required=True),
    "user_id": fields.String(required=True),
})
error = api.model("ReviewError", {"error": fields.String(required=True)})
deleted = api.model("ReviewDeleted", {"message": fields.String(required=True)})


def serialize_review(review):
    """Return public review data without expanding the user or place."""
    return {
        "id": review.id, "text": review.text, "rating": review.rating,
        "user_id": review.user_id, "place_id": review.place_id,
    }


@api.route("/", strict_slashes=False)
class ReviewList(Resource):
    """Read or add reviews."""

    @api.response(200, "All reviews", [review_model])
    def get(self):
        """List stored reviews."""
        return [serialize_review(r) for r in facade.get_all_reviews()], 200

    @api.expect(new_review, validate=False)
    @api.response(201, "Review created", review_model)
    @api.response(400, "Invalid review or reference", error)
    @authenticated(api)
    def post(self):
        """Add a review for an existing user and place."""
        try:
            review = facade.create_review(signed_payload("user_id"))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        return serialize_review(review), 201


@api.route("/<string:review_id>", strict_slashes=False)
@api.param("review_id", "Review UUID")
@api.response(404, "Review not found", error)
class ReviewResource(Resource):
    """Handle one review by its ID."""

    @api.response(200, "Review details", review_model)
    def get(self, review_id):
        """Fetch a single review."""
        review = facade.get_review(review_id)
        if review is None:
            return {"error": "Review not found"}, 404
        return serialize_review(review), 200

    @api.expect(changes, validate=False)
    @api.response(200, "Review updated", review_model)
    @api.response(400, "Invalid change", error)
    @authenticated(api, "review")
    def put(self, review_id):
        """Change the text, rating or both."""
        try:
            review = facade.update_review(review_id, request.get_json(silent=True))
        except ValueError as exc:
            return {"error": str(exc)}, 400
        if review is None:
            return {"error": "Review not found"}, 404
        return serialize_review(review), 200

    @api.response(200, "Review deleted", deleted)
    @authenticated(api, "review")
    def delete(self, review_id):
        """Delete a review and detach both reverse links."""
        if not facade.delete_review(review_id):
            return {"error": "Review not found"}, 404
        return {"message": "Review deleted successfully"}, 200
