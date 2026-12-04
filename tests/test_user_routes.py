import re
import unittest

from app import create_app
from app.shared.database import db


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


if __name__ == "__main__":
    unittest.main()
