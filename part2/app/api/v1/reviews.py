"""Reserve the reviews namespace for version one."""
from flask_restx import Namespace

api = Namespace("reviews", description="Operations on reviews")
