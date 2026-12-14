"""Register versioned namespaces with Flask-RESTX."""
from . import amenities, auth, places, reviews, users

namespaces = (auth.api, users.api, places.api, reviews.api, amenities.api)
