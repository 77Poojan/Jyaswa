# app/user/__init__.py

_EXPORTS = {
    "SOCIAL_AUTH": ".constants",
    "USER_TYPE": ".constants",
    "APPLE_PUBLIC_KEYS_URL": ".constants",
    "User": ".models",
    "UserRating": ".models",
    "UserSchema": ".schema",
    "generate_reset_token": ".schema",
    "generate_otp_uuid": ".schema",
    "generate_unique_otp": ".schema",
    "is_user_active": ".permissions",
    "send_email": ".utils",
    "send_otp_verification": ".utils",
    "authenticate_google_user": ".utils",
}


def __getattr__(name):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    from importlib import import_module

    value = getattr(import_module(module_name, __name__), name)
    globals()[name] = value
    return value


def create_user_app(app):
    """Register user blueprints."""
    from .user import rating_user_routes, user_packages_routes, user_routes
    from .admin import user_admin_routes

    app.register_blueprint(user_routes, url_prefix="/user")
    app.register_blueprint(rating_user_routes, url_prefix="/user/rating")
    app.register_blueprint(user_packages_routes, url_prefix="/user/package")
    app.register_blueprint(user_admin_routes, url_prefix="/admin")
