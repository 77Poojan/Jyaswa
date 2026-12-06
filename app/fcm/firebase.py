import base64
import json
import os

import firebase_admin
from firebase_admin import credentials, firestore


def get_firestore_client():
    try:
        app = firebase_admin.get_app()
    except ValueError:
        encoded_credentials = os.getenv("FIREBASE_CRED_PATH")
        if not encoded_credentials:
            raise RuntimeError("FIREBASE_CRED_PATH is not configured.")

        try:
            credentials_json = base64.b64decode(encoded_credentials, validate=True)
            credential_data = json.loads(credentials_json)
        except ValueError as error:
            raise ValueError(
                "FIREBASE_CRED_PATH must be base64-encoded JSON."
            ) from error

        app = firebase_admin.initialize_app(credentials.Certificate(credential_data))

    return firestore.client(app)


def get_firestore_collection(name: str):
    return get_firestore_client().collection(name)
