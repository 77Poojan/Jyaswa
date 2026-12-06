import os
import unittest
from unittest.mock import patch

from app import create_app
from app.business_listing.models import BusinessListing
from app.location.models import Location
from app.location.schema import LocationSchema
from app.report.models import Report
from app.report.routes import _paginate_reports
from app.shared.database import db
from app.user.models import User
from scripts.seed_test_data import seed_test_data
from tests.test_support import TEST_JWT_KEY, auth_headers


class ReportLocationTests(unittest.TestCase):
    def setUp(self):
        self.jwt_key_patcher = patch.dict(os.environ, {"JWT_KEY": TEST_JWT_KEY})
        self.jwt_key_patcher.start()
        self.addCleanup(self.jwt_key_patcher.stop)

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
        self.client = self.app.test_client()

        with self.app.app_context():
            db.create_all()
            seed_test_data("TestUser123!")
            self.reporter = User.query.filter_by(
                email="test.user@example.test",
                user_type="USER",
            ).one()
            self.reporter_uuid = self.reporter.uuid
            self.listing = BusinessListing.query.filter_by(
                business_email="test.coffee@example.test"
            ).one()
            self.listing_uuid = self.listing.uuid
            self.owner_uuid = self.listing.user.uuid

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()

    def test_location_schema_loads_location_fields(self):
        location_data = LocationSchema().load(
            {
                "country": "Test Country",
                "state": "Test State",
                "city": "Test City",
                "postal_code": "12345",
                "geohash": "u4pruydqqvj",
            }
        )

        self.assertEqual(location_data["country"], "Test Country")
        self.assertEqual(location_data["postal_code"], "12345")

    def test_location_uuid_default_is_unique(self):
        with self.app.app_context():
            first = Location(country="Test Country", city="First")
            second = Location(country="Test Country", city="Second")
            db.session.add_all([first, second])
            db.session.flush()

            self.assertNotEqual(first.uuid, second.uuid)

    def test_country_endpoint_returns_unique_names(self):
        with self.app.app_context():
            db.session.add_all(
                [
                    Location(country="Unique Test Country", city="First"),
                    Location(country="Unique Test Country", city="Second"),
                ]
            )
            db.session.commit()

        response = self.client.get("/location/countries/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json().count("Unique Test Country"), 1)

    def test_business_report_targets_listing_owner(self):
        response = self.client.post(
            "/report/create/",
            headers=auth_headers(self.reporter),
            json={
                "title": "Incorrect listing price",
                "description": "The price shown is not correct.",
                "type": "business",
                "status": "pending",
                "business_uuid": self.listing_uuid,
            },
        )

        self.assertEqual(response.status_code, 201)
        with self.app.app_context():
            report = Report.query.filter_by(business_uuid=self.listing_uuid).one()
            self.assertEqual(report.reported_to, self.owner_uuid)
            self.assertEqual(report.type, "BUSINESS")
            self.assertEqual(report.status, "PENDING")

    def test_report_pagination_fetches_requested_page(self):
        with self.app.app_context():
            db.session.add_all(
                [
                    Report(
                        title=f"Report title {index}",
                        description=f"Report description {index}",
                        type="USER",
                        status="PENDING",
                        reported_by=self.reporter_uuid,
                        reported_to=self.reporter_uuid,
                    )
                    for index in range(3)
                ]
            )
            db.session.commit()

            result = _paginate_reports(
                Report.query.order_by(Report.created_at.asc()),
                page=2,
                per_page=1,
            )

        self.assertEqual(result["total_items"], 3)
        self.assertEqual(result["total_pages"], 3)
        self.assertEqual(result["current_page"], 2)
        self.assertEqual(len(result["data"]), 1)


if __name__ == "__main__":
    unittest.main()
