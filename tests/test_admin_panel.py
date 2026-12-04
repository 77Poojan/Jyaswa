import re
import unittest

from app import create_app
from app.shared.database import db
from app.user.models import User


class AdminPanelTests(unittest.TestCase):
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
            admin = User(
                email="admin@example.test",
                user_type="ADMIN",
                is_active=True,
                user_verified=True,
                email_verified=True,
            )
            admin.set_password("AdminTest123!")
            db.session.add(admin)

            ordinary_user = User(
                email="user@example.test",
                user_type="USER",
                is_active=True,
                user_verified=True,
                email_verified=True,
            )
            ordinary_user.set_password("UserTest123!")
            db.session.add(ordinary_user)
            db.session.commit()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()

    def _csrf_token(self, html):
        match = re.search(
            r'name="csrf_token" type="hidden" value="([^"]+)"',
            html,
        )
        self.assertIsNotNone(match)
        return match.group(1)

    def test_panel_requires_admin_and_supports_session_logout(self):
        response = self.client.get("/admin-panel/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin-panel/login/", response.location)

        login_page = self.client.get(response.location)
        login_html = login_page.get_data(as_text=True)
        self.assertIn('class="admin-login"', login_html)
        self.assertIn("admin_panel.css", login_html)
        csrf_token = self._csrf_token(login_html)
        login_response = self.client.post(
            response.location,
            data={
                "csrf_token": csrf_token,
                "email": "admin@example.test",
                "password": "AdminTest123!",
            },
            follow_redirects=True,
        )
        dashboard_html = login_response.get_data(as_text=True)
        self.assertEqual(login_response.status_code, 200)
        self.assertIn("Workspace overview", dashboard_html)
        self.assertIn("Registered users", dashboard_html)
        self.assertIn("Protected admin area", dashboard_html)
        self.assertIn("admin_panel.css", dashboard_html)

        users_response = self.client.get("/admin-panel/admin_panel_users/")
        self.assertEqual(users_response.status_code, 200)
        users_html = users_response.get_data(as_text=True)
        self.assertNotIn("password", users_html.lower())
        self.assertIn("Sign out", users_html)

        dashboard = self.client.get("/admin-panel/")
        logout_csrf_token = self._csrf_token(dashboard.get_data(as_text=True))
        logout_response = self.client.post(
            "/admin-panel/logout/",
            data={"csrf_token": logout_csrf_token},
            follow_redirects=True,
        )
        self.assertEqual(logout_response.status_code, 200)
        self.assertIn("Jyaswa Admin", logout_response.get_data(as_text=True))

        protected_response = self.client.get("/admin-panel/admin_panel_users/")
        self.assertEqual(protected_response.status_code, 302)

    def test_login_rejects_non_admin_accounts(self):
        login_page = self.client.get("/admin-panel/login/")
        csrf_token = self._csrf_token(login_page.get_data(as_text=True))
        response = self.client.post(
            "/admin-panel/login/",
            data={
                "csrf_token": csrf_token,
                "email": "user@example.test",
                "password": "UserTest123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Invalid email or password.", response.get_data(as_text=True))

    def test_login_requires_csrf_token(self):
        response = self.client.post(
            "/admin-panel/login/",
            data={
                "email": "admin@example.test",
                "password": "AdminTest123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        protected_response = self.client.get("/admin-panel/")
        self.assertEqual(protected_response.status_code, 302)


if __name__ == "__main__":
    unittest.main()
