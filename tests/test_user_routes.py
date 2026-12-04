import os
import re
import unittest
from unittest.mock import patch

from app import create_app
from app.business_listing.models import BusinessListing
from app.shared.database import db
from app.user.models import Package, User, UserRating
from scripts.seed_test_data import seed_test_data
from tests.test_support import TEST_JWT_KEY, auth_headers

TEST_PASSWORD = "TestUser123!"


USER_ROUTE_CASES = (
    ("POST", "/user/register/", 400, {}),
    ("POST", "/user/login/", 400, {"email": "missing@example.test"}),
    ("POST", "/user/google-login/", 400, {}),
    ("POST", "/user/apple-login/", 400, {}),
    ("POST", "/user/logout/", 401, {}),
    ("POST", "/user/verify-otp/<string:otp_uuid>/", 400, {}),
    ("POST", "/user/resend-otp/", 400, {}),
    ("POST", "/user/change-password/", 401, {}),
    ("POST", "/user/request-password-reset/", 400, {}),
    ("POST", "/user/reset-password/<string:reset_token>/", 400, {}),
    ("GET", "/user/agents/", 200, None),
    ("GET", "/user/agents/overview/", 200, None),
    ("GET", "/user/agents/<string:uuid>/", 400, None),
    ("POST", "/user/add-wishlist/", 400, {}),
    ("DELETE", "/user/remove-wishlist/", 400, {}),
    ("GET", "/user/wishlist/", 400, None),
    ("GET", "/user/check/wishlist/<string:uuid>/", 400, None),
    ("GET", "/user/wishlist-detail/", 400, None),
    ("POST", "/user/package/purchase/", 401, {}),
    ("POST", "/user/device/", 400, {}),
    ("PATCH", "/user/update/<string:uuid>/", 401, {}),
    ("GET", "/user/details/", 200, None),
    ("POST", "/user/verify-token/", 400, {}),
    ("POST", "/user/package/create/", 401, {}),
    ("GET", "/user/package/list/", 200, None),
    ("POST", "/user/package/<string:uuid>/", 400, {}),
    ("PATCH", "/user/package/update/<string:uuid>/", 401, {}),
    ("POST", "/user/package/info/", 401, {}),
    ("DELETE", "/user/package/<string:uuid>/", 401, {}),
    ("POST", "/user/rating/add/", 401, {}),
    ("GET", "/user/rating/agent/<string:uuid>/", 400, None),
    ("GET", "/user/rating/<string:uuid>/", 401, None),
    ("PATCH", "/user/rating/<string:uuid>/", 401, {}),
    ("DELETE", "/user/rating/<string:uuid>/", 401, None),
    ("GET", "/user/rating/agents-by-rating/", 200, None),
    ("POST", "/admin/request/login/", 400, {}),
    ("POST", "/admin/login/verify-otp/<string:otp_uuid>/", 400, {}),
    ("POST", "/admin/edit/user/<string:uuid>/", 401, {}),
    ("POST", "/admin/edit/business-listing/<string:business_uuid>/", 401, {}),
    ("GET", "/admin/users/", 401, None),
    ("GET", "/admin/user/<string:uuid>/", 401, None),
)


class UserRouteTests(unittest.TestCase):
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
            self.user_headers = auth_headers(
                User.query.filter_by(
                    email="test.user@example.test",
                    user_type="USER",
                ).one()
            )
            self.agent_uuid = User.query.filter_by(
                email="test.agent@example.test",
                user_type="AGENT",
            ).one().uuid
            self.listing_uuid = BusinessListing.query.filter_by(
                business_email="test.coffee@example.test"
            ).one().uuid
            self.starter_package_uuid = Package.query.filter_by(
                package_type="STARTER"
            ).one().uuid

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()

    def test_every_user_blueprint_route_has_a_case(self):
        route_blueprints = {"user", "user_package", "user_rating", "admin_routes"}
        registered_routes = {
            (method, rule.rule)
            for rule in self.app.url_map.iter_rules()
            if rule.endpoint.split(".", maxsplit=1)[0] in route_blueprints
            for method in rule.methods & {"GET", "POST", "PATCH", "DELETE"}
        }
        tested_routes = {(method, path) for method, path, _, _ in USER_ROUTE_CASES}

        self.assertSetEqual(registered_routes, tested_routes)

    def test_user_route_contracts(self):
        for method, path, expected_status, payload in USER_ROUTE_CASES:
            with self.subTest(method=method, path=path):
                response = self.client.open(
                    re.sub(r"<string:[^>]+>", "test-id", path),
                    method=method,
                    json=payload,
                )
                self.assertEqual(response.status_code, expected_status)
                self.assertTrue(response.is_json, response.get_data(as_text=True))

    def test_seeded_user_login_profile_wishlist_and_ratings(self):
        login = self.client.post(
            "/user/login/",
            json={"email": "TEST.USER@example.test", "password": TEST_PASSWORD},
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access_token", login.json)

        details = self.client.get("/user/details/", headers=self.user_headers)
        self.assertEqual(details.status_code, 200)
        self.assertEqual(details.json["details"]["email"], "test.user@example.test")

        token_check = self.client.post(
            "/user/verify-token/",
            headers=self.user_headers,
            json={},
        )
        self.assertEqual(token_check.status_code, 200)
        self.assertTrue(token_check.json["details"]["is_verified"])

        update = self.client.patch(
            f"/user/update/{details.json['details']['uuid']}/",
            headers=self.user_headers,
            json={"first_name": "Updated"},
        )
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.json["details"]["first_name"], "Updated")

        packages = self.client.get("/user/package/list/")
        self.assertEqual(packages.status_code, 200)
        self.assertEqual(len(packages.json["details"]), 3)

        package = self.client.post(
            f"/user/package/{self.starter_package_uuid}/",
        )
        self.assertEqual(package.status_code, 200)
        self.assertEqual(package.json["details"]["package_type"], "STARTER")

        package_info = self.client.post(
            "/user/package/info/",
            headers=self.user_headers,
            json={},
        )
        self.assertEqual(package_info.status_code, 200)
        self.assertEqual(package_info.json["details"]["package_type"], "STARTER")

        add_to_wishlist = self.client.post(
            "/user/add-wishlist/",
            json={
                "user_uuid": details.json["details"]["uuid"],
                "business_uuid": self.listing_uuid,
            },
        )
        self.assertEqual(add_to_wishlist.status_code, 201)

        wishlist = self.client.get("/user/wishlist/", headers=self.user_headers)
        self.assertEqual(wishlist.status_code, 200)
        self.assertEqual(wishlist.json["details"][0]["uuid"], self.listing_uuid)

        wishlist_check = self.client.get(
            f"/user/check/wishlist/{self.listing_uuid}/",
            headers=self.user_headers,
        )
        self.assertEqual(wishlist_check.status_code, 200)
        self.assertTrue(wishlist_check.json["in_wishlist"])

        wishlist_details = self.client.get(
            "/user/wishlist-detail/",
            headers=self.user_headers,
        )
        self.assertEqual(wishlist_details.status_code, 200)

        remove_from_wishlist = self.client.delete(
            "/user/remove-wishlist/",
            json={
                "user_uuid": details.json["details"]["uuid"],
                "business_uuid": self.listing_uuid,
            },
        )
        self.assertEqual(remove_from_wishlist.status_code, 204)

        agent = self.client.get(f"/user/agents/{self.agent_uuid}/")
        self.assertEqual(agent.status_code, 200)
        self.assertEqual(agent.json["details"]["email"], "test.agent@example.test")

        rating = self.client.post(
            "/user/rating/add/",
            headers=self.user_headers,
            json={
                "agent_uuid": self.agent_uuid,
                "rating": 4.5,
                "review": "Helpful test review",
            },
        )
        self.assertEqual(rating.status_code, 201)
        with self.app.app_context():
            rating_record = UserRating.query.first()
            self.assertIsNotNone(rating_record)
            rating_uuid = rating_record.uuid

        rating_details = self.client.get(
            f"/user/rating/{rating_uuid}/",
            headers=self.user_headers,
        )
        self.assertEqual(rating_details.status_code, 200)
        self.assertEqual(rating_details.json["data"]["rating"], 4.5)

        agent_ratings = self.client.get(
            f"/user/rating/agent/{self.agent_uuid}/",
        )
        self.assertEqual(agent_ratings.status_code, 200)


if __name__ == "__main__":
    unittest.main()
