"""Register versioned namespaces with Flask-RESTX."""
from . import amenities, places, reviews, users

namespaces = (users.api, places.api, reviews.api, amenities.api)
