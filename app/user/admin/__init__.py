from flask import Blueprint


user_admin_routes = Blueprint("admin_routes", __name__)

from . import auth_routes as _auth_routes
from . import management_routes as _management_routes

__all__ = ["user_admin_routes"]
