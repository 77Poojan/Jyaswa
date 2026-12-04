from app.shared.database import db
from app.user.models import Package, User

USER_SAMPLES = (
    {
        "key": "user",
        "email": "test.user@example.test",
        "first_name": "Test",
        "last_name": "User",
        "user_type": "USER",
        "city": "Kathmandu",
        "country": "Nepal",
        "phone_number": "9800000001",
        "is_root_user": False,
    },
    {
        "key": "agent",
        "email": "test.agent@example.test",
        "first_name": "Test",
        "last_name": "Agent",
        "user_type": "AGENT",
        "city": "Pokhara",
        "country": "Nepal",
        "phone_number": "9800000002",
        "is_root_user": True,
    },
)


def seed_users(password: str, starter_package: Package) -> dict[str, User]:
    users = {}
    for data in USER_SAMPLES:
        user = User.query.filter_by(
            email=data["email"],
            user_type=data["user_type"],
        ).first()
        if user is None:
            user = User(email=data["email"], user_type=data["user_type"])
            db.session.add(user)

        for field in (
            "first_name",
            "last_name",
            "city",
            "country",
            "phone_number",
            "is_root_user",
        ):
            setattr(user, field, data[field])

        user.set_password(password)
        user.email_verified = True
        user.user_verified = True
        user.is_active = True
        user.is_blocked = False
        user.skip_otp = True

        if data["key"] == "user":
            user.package = starter_package
            user.is_member = True

        users[data["key"]] = user

    db.session.flush()
    return users
