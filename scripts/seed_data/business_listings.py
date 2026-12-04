from app.business_listing.models import BusinessListing
from app.shared.database import db
from app.user.models import User

BUSINESS_LISTING_SAMPLES = (
    {
        "name": "Test Coffee House",
        "business_email": "test.coffee@example.test",
        "price": 125000,
        "previous_price": 140000,
        "description": "A sample cafe listing for API and UI testing.",
        "for_rent": False,
        "is_negotiable": True,
    },
    {
        "name": "Test Warehouse Rental",
        "business_email": "test.warehouse@example.test",
        "price": 2500,
        "previous_price": None,
        "description": "A sample commercial rental listing for testing.",
        "for_rent": True,
        "is_negotiable": False,
    },
)


def seed_business_listings(owner: User, agent: User) -> list[BusinessListing]:
    listings = []
    for data in BUSINESS_LISTING_SAMPLES:
        listing = BusinessListing.query.filter_by(
            business_email=data["business_email"]
        ).first()
        if listing is None:
            listing = BusinessListing()
            db.session.add(listing)

        for field, value in data.items():
            setattr(listing, field, value)

        listing.is_active = True
        listing.is_approved = True
        listing.is_verified = True
        listing.is_expired = False
        listing.is_pending = False
        listing.is_sold = False
        listing.is_rejected = False
        listing.agent_status = "APPROVED"
        listing.user = owner
        listing.agent = agent
        listing.created_by_user = owner
        listing.updated_by_user = owner
        listings.append(listing)

    db.session.flush()
    return listings
