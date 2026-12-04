import unittest

from app import create_app
from app.shared.database import db
from app.user.models import User
from scripts.create_admin_user import create_admin_user


class CreateAdminUserTests(unittest.TestCase):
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
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.session.remove()
        db.engine.dispose()
        self.app_context.pop()

    def test_creates_active_admin_with_hashed_password(self):
        admin = create_admin_user("  ADMIN@example.test ", "AdminTest123!")

        self.assertEqual(admin.email, "admin@example.test")
        self.assertEqual(admin.user_type, "ADMIN")
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.user_verified)
        self.assertTrue(admin.email_verified)
        self.assertFalse(admin.is_root_user)
        self.assertTrue(admin.check_password("AdminTest123!"))
        self.assertNotEqual(admin.password, "AdminTest123!")

    def test_refuses_duplicate_email(self):
        create_admin_user("admin@example.test", "AdminTest123!")

        with self.assertRaisesRegex(ValueError, "already exists"):
            create_admin_user("ADMIN@example.test", "AdminTest123!")

        self.assertEqual(User.query.filter_by(email="admin@example.test").count(), 1)

    def test_rejects_weak_password(self):
        with self.assertRaisesRegex(ValueError, "at least 8 characters"):
            create_admin_user("admin@example.test", "password")

        self.assertEqual(User.query.count(), 0)


if __name__ == "__main__":
    unittest.main()
