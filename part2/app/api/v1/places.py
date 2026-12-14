"""Reserve the places namespace for version one."""
from flask_restx import Namespace

api = Namespace("places", description="Operations on places")
