def create_stripe_blueprint(app):
    """
    Register the Stripe payment blueprint with the application.

    Args:
        app: The Flask application instance where the Stripe blueprint will be registered.
    """
    import stripe
    from .routes import stripe_routes

    app.register_blueprint(stripe_routes, url_prefix='/stripe')