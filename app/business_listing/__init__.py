# app/business_listing/__init__.py
_EXPORTS = {
    "BusinessListing": ".models",
    "BusinessListingView": ".models",
    "Category": ".models",
    "BusinessTags": ".models",
    "BusinessImage": ".models",
    "BusinessListingSchema": ".schema",
    "BusinessListingCategorySchema": ".schema",
    "BusinessListingCreateCategorySchema": ".schema",
}


def __getattr__(name):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    from importlib import import_module

    value = getattr(import_module(module_name, __name__), name)
    globals()[name] = value
    return value


def create_business_listing_app(app):
    """Register business listing blueprints."""
    from .routes import business_listing_routes
    from .business_listing_image_routes import business_image_routes
    from .business_categories_routes import business_categories_routes
    from .business_listing_tags_routes import business_listing_tags_routes

    app.register_blueprint(business_listing_routes, url_prefix="/business-listing")
    app.register_blueprint(business_image_routes, url_prefix='/business-image')
    app.register_blueprint(business_categories_routes, url_prefix='/business-list-categories')
    app.register_blueprint(business_listing_tags_routes, url_prefix='/business-tags')