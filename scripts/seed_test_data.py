"""Seed a local SQLite database with sample users, packages, and listings."""

import argparse
import json
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.shared.database import db
from scripts.seed_data.business_listings import seed_business_listings
from scripts.seed_data.packages import seed_packages
from scripts.seed_data.users import seed_users

TEST_PASSWORD = "TestUser123!"
TEST_DATABASE_URI = "sqlite:///test_data.sqlite3"


def seed_test_data(password: str) -> dict:
    packages = seed_packages()
    users = seed_users(password, packages["starter"])
    listings = seed_business_listings(users["user"], users["agent"])

    db.session.commit()
    return {
        "user": {
            "email": users["user"].email,
            "uuid": users["user"].uuid,
        },
        "agent": {
            "email": users["agent"].email,
            "uuid": users["agent"].uuid,
        },
        "packages": [
            {
                "package_type": package.package_type,
                "uuid": package.uuid,
            }
            for package in packages.values()
        ],
        "password": password,
        "business_listings": [
            {
                "name": listing.name,
                "business_email": listing.business_email,
                "uuid": listing.uuid,
            }
            for listing in listings
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-uri",
        default=TEST_DATABASE_URI,
        help=f"SQLite database URI (default: {TEST_DATABASE_URI})",
    )
    parser.add_argument(
        "--password",
        default=TEST_PASSWORD,
        help="Password assigned to the seeded test accounts.",
    )
    args = parser.parse_args()

    database_url = make_url(args.database_uri)
    if database_url.get_backend_name() != "sqlite":
        parser.error("Only SQLite databases are allowed for test data.")

    app, _, _ = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": args.database_uri,
            "SQLALCHEMY_TRACK_MODIFICATIONS": False,
            "JWT_SECRET_KEY": "test-only-secret",
            "CELERY_BROKER_URL": None,
            "CELERY_RESULT_BACKEND": None,
        }
    )

    if database_url.database and database_url.database != ":memory:":
        database_path = Path(database_url.database).expanduser()
        if not database_path.is_absolute():
            database_path = Path(app.instance_path) / database_path
        database_path.resolve().parent.mkdir(parents=True, exist_ok=True)

    with app.app_context():
        db.create_all()
        try:
            result = seed_test_data(args.password)
        except SQLAlchemyError:
            db.session.rollback()
            raise

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
