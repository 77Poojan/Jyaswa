# app/blog/__init__.py
def create_report_app(app):
    """Register report blueprints."""
    from .routes import report_routes

    app.register_blueprint(report_routes, url_prefix="/report")
