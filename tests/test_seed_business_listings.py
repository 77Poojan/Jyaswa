import unittest

from app import create_app
from app.business_listing.models import BusinessListing
from app.shared.database import db
from app.user.models import User
from scripts.seed_data.business_listings import seed_business_listings


class SeedBusinessListingsTests(unittest.TestCase):
    def setUp(self):
        self.app, _, _ = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SQLALCHEMY_TRACK_MODIFICATIONS": False,
                "JWT_SECRET_KEY": "test-jwt-secret",
                "SECRET_KEY": "test-session-secret",
                "RATELIMIT_STORAGE_URI": "memory://",
                "CELERY_BROKER_URL": None,
                "CELERY_RESULT_BACKEND": None,
            }
        )
        with self.app.app_context():
            db.create_all()
            owner = User(
                email="listing.owner@example.test",
                user_type="USER",
                password="test-password-hash",
            )
            agent = User(
                email="listing.agent@example.test",
                user_type="AGENT",
                password="test-password-hash",
            )
            db.session.add_all([owner, agent])
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()

    def test_seed_creates_sample_listings_with_expected_fields_and_links(self):
        with self.app.app_context():
            owner = User.query.filter_by(email="listing.owner@example.test").one()
            agent = User.query.filter_by(email="listing.agent@example.test").one()
            listings = seed_business_listings(owner, agent)
            db.session.commit()
            listings_by_email = {
                listing.business_email: listing for listing in listings
            }

            self.assertEqual(len(listings), 2)
            self.assertEqual(BusinessListing.query.count(), 2)

            coffee_house = listings_by_email["test.coffee@example.test"]
            self.assertEqual(coffee_house.name, "Test Coffee House")
            self.assertEqual(coffee_house.price, 125000)
            self.assertEqual(coffee_house.previous_price, 140000)
            self.assertFalse(coffee_house.for_rent)
            self.assertTrue(coffee_house.is_negotiable)

            warehouse = listings_by_email["test.warehouse@example.test"]
            self.assertEqual(warehouse.name, "Test Warehouse Rental")
            self.assertEqual(warehouse.price, 2500)
            self.assertIsNone(warehouse.previous_price)
            self.assertTrue(warehouse.for_rent)
            self.assertFalse(warehouse.is_negotiable)

            for listing in listings:
                self.assertEqual(listing.user_id, owner.id)
                self.assertEqual(listing.created_by, owner.id)
                self.assertEqual(listing.updated_by, owner.id)
                self.assertEqual(listing.agent_assigned_id, agent.id)
                self.assertTrue(listing.is_active)
                self.assertTrue(listing.is_approved)
                self.assertTrue(listing.is_verified)
                self.assertFalse(listing.is_expired)
                self.assertFalse(listing.is_pending)
                self.assertFalse(listing.is_sold)
                self.assertFalse(listing.is_rejected)
                self.assertEqual(listing.agent_status, "APPROVED")

    def test_reseeding_does_not_duplicate_listings(self):
        with self.app.app_context():
            owner = User.query.filter_by(email="listing.owner@example.test").one()
            agent = User.query.filter_by(email="listing.agent@example.test").one()
            first_seed = seed_business_listings(owner, agent)
            first_uuids = {
                listing.business_email: listing.uuid for listing in first_seed
            }

            second_seed = seed_business_listings(owner, agent)

            self.assertEqual(BusinessListing.query.count(), 2)
            self.assertEqual(
                first_uuids,
                {listing.business_email: listing.uuid for listing in second_seed},
            )


if __name__ == "__main__":
    unittest.main()
