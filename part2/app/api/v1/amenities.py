"""Reserve the amenities namespace for version one."""
from flask_restx import Namespace

api = Namespace("amenities", description="Operations on amenities")
