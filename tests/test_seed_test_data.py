import unittest

from app import create_app
from app.business_listing.models import BusinessListing
from app.shared.database import db
from app.user.models import Package, User
from scripts.seed_test_data import seed_test_data


class SeedTestDataTests(unittest.TestCase):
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

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()

    def test_seed_creates_each_sample_group_and_links_records(self):
        with self.app.app_context():
            result = seed_test_data("SamplePass123!")

            user = User.query.filter_by(email="test.user@example.test").one()
            agent = User.query.filter_by(email="test.agent@example.test").one()
            package = Package.query.filter_by(package_type="STARTER").one()
            listings = BusinessListing.query.order_by(
                BusinessListing.business_email
            ).all()

            self.assertEqual(User.query.count(), 2)
            self.assertEqual(Package.query.count(), 3)
            self.assertEqual(len(listings), 2)
            self.assertTrue(user.check_password("SamplePass123!"))
            self.assertTrue(agent.check_password("SamplePass123!"))
            self.assertEqual(user.package_id, package.id)
            self.assertEqual(user.user_type, "USER")
            self.assertEqual(agent.user_type, "AGENT")
            self.assertTrue(all(listing.user_id == user.id for listing in listings))
            self.assertTrue(
                all(listing.agent_assigned_id == agent.id for listing in listings)
            )
            self.assertEqual(result["user"]["uuid"], user.uuid)
            self.assertEqual(len(result["packages"]), 3)
            self.assertEqual(len(result["business_listings"]), 2)

    def test_seed_is_idempotent(self):
        with self.app.app_context():
            first_result = seed_test_data("SamplePass123!")
            second_result = seed_test_data("SamplePass123!")

            self.assertEqual(User.query.count(), 2)
            self.assertEqual(Package.query.count(), 3)
            self.assertEqual(BusinessListing.query.count(), 2)
            self.assertEqual(first_result["user"], second_result["user"])
            self.assertEqual(first_result["agent"], second_result["agent"])


if __name__ == "__main__":
    unittest.main()
