# app/location/__init__.py
_EXPORTS = {
    "Location": ".models",
    "LocationSchema": ".schema",
}


def __getattr__(name):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    from importlib import import_module

    value = getattr(import_module(module_name, __name__), name)
    globals()[name] = value
    return value


def create_location_app(app):
    """Register location blueprints."""
    from .routes import location_routes

    app.register_blueprint(location_routes, url_prefix="/location")
