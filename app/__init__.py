import os
from collections.abc import Mapping
from datetime import timedelta
from typing import Any

from dotenv import load_dotenv
from flask import Flask, url_for
from flask_jwt_extended import JWTManager
from flask_mailman import Mail
from flask_migrate import Migrate

from app.shared.database import db
from app.tasks.celery import make_celery

MAX_CONTENT_LENGTH = 20 * 1024 * 1024


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is not configured.")
    return value


def _configure_app(app: Flask) -> None:
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH,
        SQLALCHEMY_DATABASE_URI=_required_env("SQLALCHEMY_DATABASE_URI"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=_required_env("JWT_SECRET_KEY"),
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or _required_env("JWT_SECRET_KEY"),
        JWT_HEADER_TYPE="JWT",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower()
        == "true",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=1),
        CELERY_BROKER_URL=os.getenv("CELERY_BROKER_URL"),
        CELERY_RESULT_BACKEND=os.getenv("CELERY_RESULT_BACKEND"),
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI")
        or os.getenv("CELERY_BROKER_URL"),
    )


def _configure_mail(app: Flask) -> Mail:
    username = _required_env("MAIL_USERNAME")
    password = _required_env("MAIL_PASSWORD")
    sender = _required_env("MAIL_DEFAULT_SENDER")

    app.config.update(
        MAIL_SERVER="smtp.sendgrid.net",
        MAIL_PORT=2525,
        MAIL_USE_TLS=True,
        MAIL_USERNAME=username,
        MAIL_PASSWORD=password,
        MAIL_DEFAULT_SENDER=sender,
    )
    return Mail(app)


def _register_blueprints(app: Flask) -> None:
    from importlib import import_module

    # SQLAlchemy relationships use string class names. Load all model modules
    # before schemas and blueprints trigger relationship configuration.
    for module_name in (
        "app.location.models",
        "app.business_listing.models",
        "app.blog.models",
        "app.report.models",
        "app.device.models",
        "app.user.models",
    ):
        import_module(module_name)

    from app.blog import create_blog_app
    from app.business_listing import create_business_listing_app
    from app.device import create_device_app
    from app.location import create_location_app
    from app.report import create_report_app
    from app.stripe_payment import create_stripe_blueprint
    from app.user import create_user_app

    create_user_app(app)
    create_business_listing_app(app)
    create_blog_app(app)
    create_location_app(app)
    create_device_app(app)
    create_report_app(app)
    create_stripe_blueprint(app)

    from app.swagger import register_swagger

    register_swagger(app)

    from app.admin_panel import register_admin_panel

    register_admin_panel(app)


def create_app(test_config: Mapping[str, Any] | None = None):
    load_dotenv()
    app = Flask(__name__, template_folder="templates")
    app.config.from_mapping(MAX_CONTENT_LENGTH=MAX_CONTENT_LENGTH)

    if test_config is not None:
        app.config.update(test_config)
        app.config.setdefault("TESTING", True)
        if not app.config.get("SECRET_KEY"):
            app.config["SECRET_KEY"] = app.config.get("JWT_SECRET_KEY")
        mail = Mail(app)
    else:
        _configure_app(app)
        mail = _configure_mail(app)

    celery = make_celery(app)
    JWTManager(app)
    db.init_app(app)
    Migrate(app, db)
    _register_blueprints(app)

    app.jinja_env.globals.update(url_for=url_for)
    return app, celery, mail
