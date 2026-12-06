import base64
import json
import unittest
from unittest.mock import ANY, Mock, patch

from flask import Flask

from app.fcm.firebase import get_firestore_client
from app.fcm.send_notification import send_mobile_notification, update_notification


class FirebaseClientTests(unittest.TestCase):
    def test_reuses_initialized_firebase_app(self):
        app = object()
        client = object()

        with (
            patch("app.fcm.firebase.firebase_admin.get_app", return_value=app),
            patch(
                "app.fcm.firebase.firestore.client", return_value=client
            ) as client_factory,
            patch("app.fcm.firebase.firebase_admin.initialize_app") as initialize,
        ):
            self.assertIs(get_firestore_client(), client)

        client_factory.assert_called_once_with(app)
        initialize.assert_not_called()

    def test_reports_missing_firebase_credentials(self):
        with (
            patch("app.fcm.firebase.firebase_admin.get_app", side_effect=ValueError),
            patch.dict("os.environ", {"FIREBASE_CRED_PATH": ""}),
            self.assertRaisesRegex(RuntimeError, "FIREBASE_CRED_PATH"),
        ):
            get_firestore_client()


class NotificationTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)

    def test_mobile_notification_decodes_and_persists_payload_once(self):
        payload = {"notification_type": "MOBILE", "details": "listing"}
        encoded_payload = base64.b64encode(json.dumps(payload).encode()).decode()

        with (
            self.app.test_request_context(),
            patch("app.fcm.send_notification.messaging.send") as send,
            patch("app.fcm.send_notification.create_notification") as create,
        ):
            response, status = send_mobile_notification(
                "New listing",
                encoded_payload,
                ["device-1", "device-2"],
            )

        self.assertEqual(status, 200)
        self.assertIn("successfully", response.get_json()["message"])
        self.assertEqual(send.call_count, 2)
        create.assert_called_once_with(payload)

    def test_update_notification_uses_request_json(self):
        document = Mock()
        document.get.return_value.exists = True
        collection = Mock()
        collection.document.return_value = document

        with (
            self.app.test_request_context(
                "/notifications/notification-1",
                method="PUT",
                json={"notification": "Updated"},
            ),
            patch(
                "app.fcm.send_notification.get_firestore_collection",
                return_value=collection,
            ),
        ):
            response, status = update_notification("notification-1")

        self.assertEqual(status, 200)
        self.assertEqual(response.get_json(), {"message": "Updated record."})
        document.update.assert_called_once_with(
            {"notification": "Updated", "updated_at": ANY}
        )


if __name__ == "__main__":
    unittest.main()
