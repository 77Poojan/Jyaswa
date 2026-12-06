# app/device/__init__.py
def create_device_app(app):
    """Register device blueprints."""
    from .routes import device_routes

    app.register_blueprint(device_routes, url_prefix='/device') 