import base64
import json
import logging
from datetime import datetime
from typing import Any

from firebase_admin import firestore, messaging
from firebase_admin.exceptions import FirebaseError
from flask import jsonify, request
from google.api_core.exceptions import GoogleAPICallError

from app.fcm.firebase import get_firestore_client, get_firestore_collection
from app.shared.utils import paginate_result

logger = logging.getLogger(__name__)


def send_mobile_notification(
    notification_title: str,
    notification_body: str,
    device_ids: list[str],
) -> tuple[Any, int]:
    """
    Send a notification to the devices with the given device_ids.

    Args:
        device_ids (list): A list of device_ids of the devices to send the notification to.
        notification_title (str): The title of the notification.
        notification_body (dict): The body of the notification.

    Returns:
        A tuple containing a JSON object and an HTTP status code.
    """

    if not isinstance(device_ids, list):
        return jsonify({"error": "device_ids must be a list."}), 400

    try:
        decoded_body = json.loads(base64.b64decode(notification_body).decode("utf-8"))
        if not isinstance(decoded_body, dict):
            return jsonify(
                {"error": "notification_body must encode a JSON object."}
            ), 400

        for device_id in device_ids:
            message = messaging.Message(
                notification=messaging.Notification(
                    title=notification_title,
                    body=notification_body,
                ),
                token=device_id,
            )
            messaging.send(message)

        create_notification(decoded_body)
        return jsonify(
            {"message": "Notification sent successfully to all devices."}
        ), 200
    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Failed to send mobile notification")
        return jsonify({"error": f"Failed to send notification: {error}"}), 400


def send_web_notification(
    notification_title: str,
    notification_body: dict[str, Any],
    fcm_tokens: list[str],
) -> tuple[dict[str, str], int]:
    """Send a notification to a web device associated with the given FCM token."""
    try:
        for token in fcm_tokens:
            message = messaging.Message(
                notification=messaging.Notification(
                    title=notification_title,
                    body=json.dumps(notification_body, default=str),
                ),
                token=token,
            )

            messaging.send(message)

        stored_notification = {**notification_body, "notification_type": "WEB"}
        create_notification(stored_notification)
        return {"message": "Notification sent successfully."}, 200

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Failed to send web notification")
        return {"error": f"{error!s}"}, 400


def serialize_doc(doc: Any) -> dict[str, Any]:
    """
    Serialize the given Firestore document.

    :param doc: The document to serialize
    :return: The serialized document
    """
    doc_dict = doc.to_dict() or {}
    doc_dict["id"] = doc.id
    return doc_dict


def create_notification(notification: dict[str, Any]) -> tuple[Any, int]:
    """
    Create a new notification document in Firestore.

    The request body should contain the following fields:
    - notification: The notification content
    - notification_type: The type of the notification
    - device_id: The ID of the device to send the notification to

    Returns:
        A JSON response containing the ID of the created notification document
    """

    now = datetime.now()
    notification_data = {**notification, "created_at": now, "updated_at": now}

    doc_ref = get_firestore_collection("notifications").document()
    doc_ref.set(notification_data)
    return jsonify({"id": doc_ref.id}), 201


def get_notifications() -> tuple[Any, int]:
    """
    Retrieve all notifications from Firestore.

    :param request: The Flask request object
    :return: A JSON response with the list of notifications
    """
    docs = get_firestore_collection("notifications").stream()
    notifications = [serialize_doc(doc) for doc in docs]
    return jsonify(notifications), 200


def get_notification_with_filters(
    filters: dict[str, Any] | None = None,
    order_desc: bool = False,
    per_page: int = 10,
    page: int = 1,
) -> tuple[Any, int]:
    try:
        query = get_firestore_collection("notifications")
        if filters:
            for field, value in filters.items():
                query = query.where(field, "==", value)

        if order_desc:
            query = query.order_by("created_at", direction=firestore.Query.DESCENDING)

        notifications = [serialize_doc(doc) for doc in query.stream()]
        return jsonify(paginate_result(notifications, page, per_page)), 200
    except (FirebaseError, GoogleAPICallError, TypeError, ValueError):
        logger.exception("Failed to retrieve notifications")
        return jsonify(
            {"error": "An error occurred while retrieving notifications."}
        ), 400


def get_notification(notification_id: str) -> tuple[Any, int]:
    """
    Retrieve a single notification by its ID from Firestore.

    :param notification_id: The ID of the notification to retrieve
    :return: A JSON response with the notification data if found, or a 404 error if not
    """
    doc_ref = get_firestore_collection("notifications").document(notification_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({"error": "Record not found."}), 400

    return jsonify(serialize_doc(doc)), 200


def update_notification(notification_id: str) -> tuple[Any, int]:
    """
    Update the notification with the given id in Firestore.

    :param notification_id: The id of the notification to update
    :return: A JSON response with success message if successful,
             or a 400 error if not.
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required."}), 400

    updated_fields = ["notification", "notification_type", "device_id"]
    invalid_fields = [key for key in data if key not in updated_fields]

    if invalid_fields:
        return jsonify(
            {"error": "Invalid fields provided", "invalid_fields": invalid_fields}
        ), 400

    doc_ref = get_firestore_collection("notifications").document(notification_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({"error": "Record not found."}), 400

    # Add updated timestamp
    data["updated_at"] = datetime.now()
    doc_ref.update(data)
    return jsonify({"message": "Updated record."}), 200


def delete_notification(notification_id: str) -> tuple[Any, int]:
    """
    Delete a notification by its ID from Firestore.

    :param notification_id: The ID of the notification to delete
    :return: A JSON response with a success message if deleted,
             or a 404 error if not found
    """
    doc_ref = get_firestore_collection("notifications").document(notification_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({"error": "Record not found."}), 400

    doc_ref.delete()
    return jsonify({"message": "Deleted record."}), 200


def business_view_stats(data):
    fdb_business = get_firestore_client()
    business_collection = fdb_business.collection("business_view_counts")

    # Get today's date in YYYY-MM-DD format
    today_date = datetime.now().strftime("%Y-%m-%d")
    business_id = data.get("business_id")
    user_id = data.get("user_id")

    # Create or get the document for the specific business
    doc_ref = business_collection.document(business_id)
    existing_doc = doc_ref.get()

    if existing_doc.exists:
        existing_data = existing_doc.to_dict()  # Get existing data from Firestore
    else:
        existing_data = {}  # Initialize empty data if document does not exist

    # Initialize today's data if it doesn't exist yet
    if today_date not in existing_data:
        existing_data[today_date] = []

    # Append the user_id if not already present
    if user_id not in existing_data[today_date]:
        existing_data[today_date].append(user_id)

    # Update the Firestore document with the new data
    doc_ref.set(existing_data)

    # Return a success response
    return jsonify({"message": "Business view count updated successfully."}), 201


def create_business_tag(data):
    """
    Create or update business tags in Firebase with tag counting functionality.
    Each tag document contains all business UUIDs that use that tag.

    Args:
        data (dict): Contains tag_name and business_uuid

    Returns:
        tuple: JSON response and status code
    """
    try:
        # Initialize Firestore client and collection
        fdb_tags = get_firestore_client()
        tags_collection = fdb_tags.collection("business_tags")

        # Extract required data
        tag_name = data.get("tag_name")
        business_uuid = data.get("business_uuid")

        # Validate required fields
        if not tag_name or not business_uuid:
            return jsonify(
                {
                    "error": "Missing required fields. Both tag_name and business_uuid are required."
                }
            ), 400

        # Normalize tag name for consistency
        normalized_tag = tag_name.lower().strip()

        # Use tag_name as document ID
        doc_ref = tags_collection.document(normalized_tag)

        # Get existing document if any
        existing_doc = doc_ref.get()

        current_time = datetime.now()

        if existing_doc.exists:
            # Update existing document
            existing_data = existing_doc.to_dict()
            business_uuids = existing_data.get("business_uuids", [])

            # Check if business_uuid already exists
            if business_uuid not in business_uuids:
                business_uuids.append(business_uuid)
                doc_ref.update(
                    {
                        "business_uuids": business_uuids,
                        "count": len(business_uuids),
                        "updated_at": current_time,
                        "last_business_added": business_uuid,
                    }
                )
                return jsonify(
                    {"message": "Business added to existing tag successfully."}
                ), 200
            else:
                return jsonify(
                    {"message": "Business already associated with this tag."}
                ), 200
        else:
            # Create new document
            new_data = {
                "tag_name": normalized_tag,
                "business_uuids": [business_uuid],
                "count": 1,
                "created_at": current_time,
                "updated_at": current_time,
                "last_business_added": business_uuid,
            }
            doc_ref.set(new_data)
            return jsonify({"message": "Tag created successfully."}), 201

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error creating tag")
        return jsonify(
            {"error": f"An error occurred while creating tag: {error!s}"}
        ), 400


def get_tag_with_businesses(tag_name):
    """
    Get a specific tag with all businesses that use it.

    Args:
        tag_name (str): Name of the tag

    Returns:
        tuple: JSON response with tag details and status code
    """
    try:
        fdb_tags = get_firestore_client()
        tags_collection = fdb_tags.collection("business_tags")

        normalized_tag = tag_name.lower().strip()
        doc_ref = tags_collection.document(normalized_tag)
        doc = doc_ref.get()

        if not doc.exists:
            return jsonify({"error": "Tag not found."}), 404

        data = doc.to_dict()

        response = {
            "tag_name": data.get("tag_name"),
            "business_uuids": data.get("business_uuids", []),
            "count": data.get("count", 0),
            "created_at": data.get("created_at"),
            "updated_at": data.get("updated_at"),
            "last_business_added": data.get("last_business_added"),
        }

        return jsonify(response), 200

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error getting tag")
        return jsonify(
            {"error": f"An error occurred while getting tag: {error!s}"}
        ), 400


def get_all_tags_with_businesses():
    """
    Get all tags with their associated businesses.

    Returns:
        tuple: JSON response with all tags and status code
    """
    try:
        fdb_tags = get_firestore_client()
        tags_collection = fdb_tags.collection("business_tags")

        # Get all tag documents
        tag_docs = tags_collection.stream()

        all_tags = []

        for doc in tag_docs:
            data = doc.to_dict()
            tag_info = {
                "tag_name": data.get("tag_name"),
                "business_uuids": data.get("business_uuids", []),
                "count": data.get("count", 0),
                "created_at": data.get("created_at"),
                "updated_at": data.get("updated_at"),
            }
            all_tags.append(tag_info)

        # Sort by count descending
        all_tags.sort(key=lambda x: x["count"], reverse=True)

        return jsonify({"total_tags": len(all_tags), "tags": all_tags}), 200

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error getting all tags")
        return jsonify(
            {"error": f"An error occurred while getting tags: {error!s}"}
        ), 400


def get_popular_tags_view(limit=10):
    """
    Get the most popular tags based on usage count.

    Args:
        limit (int): Number of top tags to return

    Returns:
        tuple: JSON response with popular tags and status code
    """
    try:
        fdb_tags = get_firestore_client()
        tags_collection = fdb_tags.collection("business_tags")

        # Query for top tags ordered by count
        query = tags_collection.order_by(
            "count", direction=firestore.Query.DESCENDING
        ).limit(limit)
        tag_docs = query.stream()

        popular_tags = []

        for doc in tag_docs:
            data = doc.to_dict()
            popular_tags.append(
                {
                    "tag_name": data.get("tag_name"),
                    "business_uuids": data.get("business_uuids", []),
                    "count": data.get("count", 0),
                }
            )

        return jsonify({"popular_tags": popular_tags, "limit": limit}), 200

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error getting popular tags")
        return jsonify(
            {"error": f"An error occurred while getting popular tags: {error!s}"}
        ), 400


def remove_business_from_tag(tag_name, business_uuid):
    """
    Remove a business from a specific tag.

    Args:
        tag_name (str): Name of the tag
        business_uuid (str): UUID of the business to remove

    Returns:
        tuple: JSON response and status code
    """
    try:
        fdb_tags = get_firestore_client()
        tags_collection = fdb_tags.collection("business_tags")

        normalized_tag = tag_name.lower().strip()
        doc_ref = tags_collection.document(normalized_tag)
        doc = doc_ref.get()

        if not doc.exists:
            return jsonify({"error": "Tag not found."}), 400

        data = doc.to_dict()
        business_uuids = data.get("business_uuids", [])

        if business_uuid not in business_uuids:
            return jsonify({"error": "Business not found in this tag."}), 400

        # Remove business from the list
        business_uuids.remove(business_uuid)

        if len(business_uuids) > 0:
            # Update the document with remaining businesses
            doc_ref.update(
                {
                    "business_uuids": business_uuids,
                    "count": len(business_uuids),
                    "updated_at": datetime.now(),
                }
            )
            return jsonify({"message": "Business removed from tag successfully."}), 200
        else:
            # Delete the entire tag document if no businesses left
            doc_ref.delete()
            return jsonify(
                {"message": "Tag deleted as no businesses are using it."}
            ), 200

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error removing business from tag")
        return jsonify(
            {"error": f"An error occurred while removing business from tag: {error!s}"}
        ), 400


def get_businesses_by_tag(tag_name):
    """
    Get all business UUIDs that use a specific tag.

    Args:
        tag_name (str): Name of the tag

    Returns:
        tuple: JSON response with business UUIDs and status code
    """
    try:
        fdb_tags = get_firestore_client()
        tags_collection = fdb_tags.collection("business_tags")

        normalized_tag = tag_name.lower().strip()
        doc_ref = tags_collection.document(normalized_tag)
        doc = doc_ref.get()

        if not doc.exists:
            return jsonify({"error": "Tag not found."}), 404

        data = doc.to_dict()
        business_uuids = data.get("business_uuids", [])

        return jsonify(
            {
                "tag_name": normalized_tag,
                "business_uuids": business_uuids,
                "count": len(business_uuids),
            }
        ), 200

    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error getting businesses by tag")
        return jsonify(
            {"error": f"An error occurred while getting businesses: {error!s}"}
        ), 400


# New Firestore functions for Business Listing Details
def create_business_listing_details(business_listing_uuid: str, details_data: dict):
    """
    Create a new document in Firestore for business listing detailed information.
    The document ID will be the business_listing_uuid.
    """
    try:
        doc_ref = get_firestore_collection("business_listing_details").document(
            business_listing_uuid
        )
        details_data["created_at"] = datetime.now()
        details_data["updated_at"] = datetime.now()
        doc_ref.set(details_data)
        return {
            "message": "Business listing details created successfully in Firestore.",
            "uuid": business_listing_uuid,
        }, 201
    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error creating business listing details in Firestore")
        return {
            "error": f"Failed to create business listing details in Firestore: {error!s}"
        }, 400


def get_business_listing_details(business_listing_uuid: str):
    """
    Retrieve business listing detailed information from Firestore by UUID.
    """
    try:
        doc_ref = get_firestore_collection("business_listing_details").document(
            business_listing_uuid
        )
        doc = doc_ref.get()
        if doc.exists:
            return doc.to_dict(), 200
        else:
            return {"error": "Business listing details not found in Firestore."}, 404
    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error retrieving business listing details from Firestore")
        return {
            "error": f"Failed to retrieve business listing details from Firestore: {error!s}"
        }, 400


def update_business_listing_details(business_listing_uuid: str, updated_data: dict):
    """
    Update business listing detailed information in Firestore by UUID.
    """
    try:
        doc_ref = get_firestore_collection("business_listing_details").document(
            business_listing_uuid
        )
        doc = doc_ref.get()
        if not doc.exists:
            return {
                "error": "Business listing details not found in Firestore for update."
            }, 404

        updated_data["updated_at"] = datetime.now()
        doc_ref.update(updated_data)
        return {
            "message": "Business listing details updated successfully in Firestore.",
            "uuid": business_listing_uuid,
        }, 200
    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error updating business listing details in Firestore")
        return {
            "error": f"Failed to update business listing details in Firestore: {error!s}"
        }, 400


def delete_business_listing_details(business_listing_uuid: str):
    """
    Delete business listing detailed information from Firestore by UUID.
    """
    try:
        doc_ref = get_firestore_collection("business_listing_details").document(
            business_listing_uuid
        )
        doc = doc_ref.get()
        if not doc.exists:
            return {
                "error": "Business listing details not found in Firestore for deletion."
            }, 404

        doc_ref.delete()
        return {
            "message": "Business listing details deleted successfully from Firestore."
        }, 200
    except (FirebaseError, GoogleAPICallError, TypeError, ValueError) as error:
        logger.exception("Error deleting business listing details from Firestore")
        return {
            "error": f"Failed to delete business listing details from Firestore: {error!s}"
        }, 400
