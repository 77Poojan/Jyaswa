import os
import re
import unittest
from unittest.mock import patch

from app import create_app
from app.business_listing.models import BusinessListing
from app.shared.database import db
from app.user.models import User
from scripts.seed_test_data import seed_test_data
from tests.test_support import TEST_JWT_KEY, auth_headers

TEST_PASSWORD = "TestUser123!"


BUSINESS_LISTING_ROUTE_CASES = (
    ("POST", "/business-listing/register/", 401, {}),
    ("GET", "/business-listing/<string:uuid>/", 400, None),
    ("PATCH", "/business-listing/update/<string:uuid>/", 401, {}),
    ("DELETE", "/business-listing/delete/<string:uuid>/", 401, None),
    ("GET", "/business-listing/nearby/", 400, None),
    ("GET", "/business-listing/", 200, None),
    ("GET", "/business-listing/total-count/", 200, None),
    ("GET", "/business-listing/user/details/", 401, None),
    ("GET", "/business-listing/agent/<string:uuid>/", 200, None),
    ("GET", "/business-listing/admin/review/", 401, None),
    ("GET", "/business-listing/stats/count/<string:uuid>/", 401, None),
    ("GET", "/business-listing/admin/stats/count/<string:uuid>/", 401, None),
    ("GET", "/business-listing/view-count/<string:uuid>/", 400, None),
    ("GET", "/business-listing/views/daily/", 401, None),
    ("GET", "/business-listing/views/weekly/", 401, None),
    ("GET", "/business-listing/views/monthly/", 401, None),
    ("POST", "/business-listing/post_via_agent/<string:agent_uuid>/", 401, {}),
    (
        "PATCH",
        "/business-listing/post_via_agent/update/<string:listing_uuid>/",
        404,
        {},
    ),
    ("GET", "/business-listing/post_via_agent/", 401, None),
    ("POST", "/business-list-categories/create/", 401, {}),
    ("GET", "/business-list-categories/", 200, None),
    ("GET", "/business-list-categories/categories/", 200, None),
    ("GET", "/business-list-categories/<string:uuid>/", 400, None),
    ("PATCH", "/business-list-categories/update/<string:uuid>/", 401, {}),
    (
        "DELETE",
        "/business-list-categories/delete/<string:category_uuid>/",
        401,
        None,
    ),
    ("GET", "/business-list-categories/total-business-listing/", 200, None),
    (
        "GET",
        "/business-list-categories/subcategory/total-business-listing/",
        200,
        None,
    ),
    ("GET", "/business-list-categories/business-listing/", 200, None),
    ("POST", "/business-image/upload/<string:business_uuid>/", 400, {}),
    ("GET", "/business-image/list/<string:business_uuid>/", 400, None),
    ("DELETE", "/business-image/delete/<string:image_uuid>/", 400, None),
    ("PATCH", "/business-image/set-primary/<string:image_uuid>/", 400, {}),
    ("POST", "/business-image/uploads/", 400, {}),
    ("POST", "/business-tags/add-tag/", 401, {}),
    ("GET", "/business-tags/details/", 401, None),
    ("GET", "/business-tags/popular/", 200, None),
    ("POST", "/business-tags/remove-tag/", 401, {}),
    ("GET", "/business-tags/businesses-by-tag/<string:tag_name>/", 200, None),
)


class BusinessListingRouteTests(unittest.TestCase):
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
            seed_test_data(TEST_PASSWORD)
            self.user = User.query.filter_by(
                email="test.user@example.test",
                user_type="USER",
            ).one()
            agent = User.query.filter_by(
                email="test.agent@example.test",
                user_type="AGENT",
            ).one()
            self.user_uuid = self.user.uuid
            self.agent_uuid = agent.uuid
            self.user_headers = auth_headers(self.user)
            self.listing_uuid = BusinessListing.query.filter_by(
                business_email="test.coffee@example.test"
            ).one().uuid

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()

    def test_every_business_listing_blueprint_route_has_a_case(self):
        route_blueprints = {
            "business_listing",
            "business_listing_categories",
            "business_image_routes",
            "business_tags",
        }
        registered_routes = {
            (method, rule.rule)
            for rule in self.app.url_map.iter_rules()
            if rule.endpoint.split(".", maxsplit=1)[0] in route_blueprints
            for method in rule.methods & {"GET", "POST", "PATCH", "DELETE"}
        }
        tested_routes = {
            (method, path)
            for method, path, _, _ in BUSINESS_LISTING_ROUTE_CASES
        }

        self.assertSetEqual(registered_routes, tested_routes)

    def test_business_listing_route_contracts(self):
        for method, path, expected_status, payload in BUSINESS_LISTING_ROUTE_CASES:
            with self.subTest(method=method, path=path):
                request_path = re.sub(r"<string:[^>]+>", "test-id", path)
                if path == "/business-listing/admin/review/":
                    with patch("app.business_listing.routes.jwt_validation", return_value=None):
                        response = self.client.open(
                            request_path,
                            method=method,
                            json=payload,
                        )
                elif path == "/business-listing/post_via_agent/":
                    with patch("app.business_listing.routes.jwt_validation", return_value=None):
                        response = self.client.open(
                            request_path,
                            method=method,
                            json=payload,
                        )
                elif path == "/business-tags/popular/":
                    with patch(
                        "app.business_listing.business_listing_tags_routes.get_popular_tags_view",
                        return_value=({"tags": []}, 200),
                    ):
                        response = self.client.open(
                            request_path,
                            method=method,
                            json=payload,
                        )
                elif path.startswith("/business-tags/businesses-by-tag/"):
                    with patch(
                        "app.business_listing.business_listing_tags_routes.get_businesses_by_tag",
                        return_value=({"businesses": []}, 200),
                    ):
                        response = self.client.open(
                            request_path,
                            method=method,
                            json=payload,
                        )
                else:
                    response = self.client.open(
                        request_path,
                        method=method,
                        json=payload,
                    )

                self.assertEqual(response.status_code, expected_status)
                self.assertTrue(response.is_json, response.get_data(as_text=True))

    def test_seeded_listing_read_and_view_routes(self):
        with patch(
            "app.business_listing.schema.get_business_listing_details",
            return_value=({}, 404),
        ):
            listing = self.client.get(f"/business-listing/{self.listing_uuid}/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(
            listing.json["details"]["name"],
            "Test Coffee House",
        )

        user_listings = self.client.get(
            "/business-listing/user/details/",
            headers=self.user_headers,
        )
        self.assertEqual(user_listings.status_code, 200)
        self.assertEqual(user_listings.json["total_items"], 2)

        agent_listings = self.client.get(
            f"/business-listing/agent/{self.agent_uuid}/",
        )
        self.assertEqual(agent_listings.status_code, 200)
        self.assertEqual(agent_listings.json["total_items"], 2)

        listing_counts = self.client.get(
            f"/business-listing/stats/count/{self.user_uuid}/",
        )
        self.assertEqual(listing_counts.status_code, 200)
        self.assertEqual(
            listing_counts.json["details"][0]["total_posted_listings"],
            2,
        )

        images = self.client.get(f"/business-image/list/{self.listing_uuid}/")
        self.assertEqual(images.status_code, 200)
        self.assertEqual(images.json, [])

        with patch("app.business_listing.routes.business_view_stats"):
            views = self.client.get(
                f"/business-listing/view-count/{self.listing_uuid}/",
                headers=self.user_headers,
            )
        self.assertEqual(views.status_code, 200)
        self.assertEqual(views.json["views_count"], 1)


if __name__ == "__main__":
    unittest.main()
