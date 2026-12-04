"""Interactively create an ADMIN account in the app-configured database."""

from getpass import getpass

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.shared.database import db
from app.user.models import User


def create_admin_user(email: str, password: str) -> User:
    email = email.strip().lower()
    if not email or "@" not in email:
        raise ValueError("Enter a valid email address.")
    if len(password) < 8 or not any(
        not character.isalpha() and not character.isdigit() for character in password
    ):
        raise ValueError(
            "Password must be at least 8 characters and contain a special character."
        )

    existing_user = User.query.filter(func.lower(User.email) == email).first()
    if existing_user:
        raise ValueError("An account already exists with that email address.")

    admin = User(
        first_name="Admin",
        email=email,
        user_type="ADMIN",
        email_verified=True,
        user_verified=True,
        is_active=True,
    )
    admin.set_password(password)
    db.session.add(admin)

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise

    return admin


def main() -> None:
    email = input("Admin email: ").strip()
    password = getpass("Admin password: ")
    password_confirmation = getpass("Confirm password: ")
    if password != password_confirmation:
        raise SystemExit("Passwords do not match.")

    confirmation = input(
        "This writes to the database configured for the app. "
        "Type CREATE ADMIN to continue: "
    )
    if confirmation != "CREATE ADMIN":
        raise SystemExit("Admin creation cancelled.")

    app, _, _ = create_app()
    with app.app_context():
        try:
            admin = create_admin_user(email, password)
        except ValueError as error:
            raise SystemExit(str(error)) from error
        admin_email = admin.email
        admin_uuid = admin.uuid

    print(f"Admin account created: {admin_email} ({admin_uuid})")


if __name__ == "__main__":
    main()
