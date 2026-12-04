def create_blog_app(app):
    """Register blog blueprints."""
    from .blog import blog_comment_routes, blog_image_routes, blog_routes
    from .events import event_routes
    from .faq import faq_routes
    from .legal_advices import legal_advices_routes
    from .tips_routes import tips_routes

    app.register_blueprint(blog_routes, url_prefix="/blog")
    app.register_blueprint(blog_image_routes, url_prefix="/blog-image")
    app.register_blueprint(blog_comment_routes, url_prefix="/blog-comment")
    app.register_blueprint(event_routes, url_prefix="/event")
    app.register_blueprint(faq_routes, url_prefix="/faq")
    app.register_blueprint(legal_advices_routes, url_prefix="/legal_advices")
    app.register_blueprint(tips_routes, url_prefix="/tips")
