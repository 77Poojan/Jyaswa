"""Create and verify a marker document in the Firestore notifications collection.

Run with: poetry run python -m scripts.verify_firestore_collection
"""

from datetime import UTC, datetime

from dotenv import load_dotenv

from app.fcm.firebase import get_firestore_collection

TEST_DOCUMENT_ID = "firestore-setup-test"


def main() -> None:
    load_dotenv()

    document_ref = get_firestore_collection("notifications").document(TEST_DOCUMENT_ID)
    document_ref.set(
        {
            "test_record": True,
            "purpose": "verify_firestore_collection",
            "created_at": datetime.now(UTC),
        }
    )
    if not document_ref.get().exists:
        raise RuntimeError("The Firestore collection marker could not be read back.")

    print(f"Created and verified notifications/{TEST_DOCUMENT_ID}")


if __name__ == "__main__":
    main()
