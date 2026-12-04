from app.shared.database import db
from app.user.models import Package

PACKAGE_SAMPLES = (
    {
        "key": "starter",
        "package_type": "STARTER",
        "price_per_month": 9.99,
        "price_per_year": 99.00,
        "postings_per_week": 2,
        "multiple_images": False,
        "multiple_videos": False,
        "featured_listings": False,
        "badge_listings": False,
        "membership_listings": False,
        "advertise_listings": False,
    },
    {
        "key": "professional",
        "package_type": "PROFESSIONAL",
        "price_per_month": 29.99,
        "price_per_year": 299.00,
        "postings_per_week": 10,
        "multiple_images": True,
        "multiple_videos": True,
        "featured_listings": True,
        "badge_listings": True,
        "membership_listings": False,
        "advertise_listings": False,
    },
    {
        "key": "business",
        "package_type": "BUSINESS",
        "price_per_month": 59.99,
        "price_per_year": 599.00,
        "postings_per_week": 25,
        "multiple_images": True,
        "multiple_videos": True,
        "featured_listings": True,
        "badge_listings": True,
        "membership_listings": True,
        "advertise_listings": True,
    },
)


def seed_packages() -> dict[str, Package]:
    packages = {}
    for data in PACKAGE_SAMPLES:
        package = Package.query.filter_by(package_type=data["package_type"]).first()
        if package is None:
            package = Package(package_type=data["package_type"])
            db.session.add(package)

        for field, value in data.items():
            if field not in {"key", "package_type"}:
                setattr(package, field, value)
        package.package_type = data["package_type"]
        package.is_active = True
        packages[data["key"]] = package

    db.session.flush()
    return packages
