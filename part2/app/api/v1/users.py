"""Reserve the users namespace for version one."""
from flask_restx import Namespace

api = Namespace("users", description="Operations on users")
