import secrets, string

from marshmallow import ValidationError
from app.fcm.schema import NotificationSchema
from app.fcm.utils import decrypt_fcm_token
from app.shared.jwt import jwt_validation
from app.user.constants import USER_TYPE
from app.user.permissions import is_user_active, is_user_admin_user
from app.device.constants import TOKEN_TYPE
from app.device.models import Device
from app.device.schema import device_schema, devices_schema
from app.shared.crud import get_by_uuid, update, delete, get_by_uuid
from flask import request, Blueprint, jsonify
from app.shared.database import db
from sqlalchemy.exc import SQLAlchemyError

device_routes = Blueprint("device_routes", __name__)

def generate_unique_device_id(length: int = 10) -> str:
    """
    Generates a unique, random FCM token of a given length.

    Args:
        length (int): The length of the token. Defaults to 10.

    Returns:
        str: The generated token.
    """
    allowed_characters = string.ascii_letters + string.digits + "-_~"
    while True:
        token = "".join(secrets.choice(allowed_characters) for _ in range(length))
        if not Device.query.filter_by(fcm_token=token).first():
            return token


# Route to create a new device
@device_routes.route("/", methods=["POST"])
@is_user_active
def register_device():
    """
    Registers a new device.

    Request Body:
        device_id (str): The unique identifier of the device.
        fcm_token (str): The FCM token of the device.
        token_type (str): The type of the token (WEB or MOBILE).

    Returns:
        A JSON response containing a success message and the device data if the device is created successfully,
        or an error message if the request is invalid or the device already exists.
    """
    request_data = request.get_json()
    current_user = jwt_validation()
    request_data["user_uuid"] = current_user.uuid
    request_data["token_type"] = request_data["token_type"].upper() if request_data["token_type"] else None

    if request_data["token_type"] == TOKEN_TYPE[0] and current_user.user_type != USER_TYPE[2]:
        return jsonify({"error": "Only admin access for web notification."}), 400
    
    # Validate the request data
    if "token_type" not in request_data:
        return jsonify({"error": "token_type is required."}), 400
    
    if "fcm_token" not in request_data:
        return jsonify({"error": "token_type is required."}), 400
    
    if request_data["fcm_token"]:
        request_data["fcm_token"] = decrypt_fcm_token(request_data["fcm_token"])
        
    # Check if the device already exists
    if request_data.get("token_type") == TOKEN_TYPE[1]:
        existing_device = Device.query.filter_by(device_id=request_data["device_id"], token_type=request_data["token_type"]).first()
    else:
        existing_device = Device.query.filter_by(user_uuid=current_user.uuid, token_type=request_data["token_type"]).first()
    
    if existing_device:
        # Handle existing WEB token type device
        validation_errors = device_schema.validate(request_data, partial=True)
        if validation_errors:
            return jsonify({"errors": validation_errors}), 400

        try:
            updated_device = update(existing_device, request_data)
            return jsonify({"message": f"Device {updated_device.uuid} updated successfully."}), 200
        except SQLAlchemyError as error:
            db.session.rollback()
            return jsonify({"error": str(error)}), 400
        except Exception:
            db.session.rollback()
            return jsonify({"error": "Error in processing data."}), 400
        
    # Create a new device if the device does not exist
    try:
        if request_data["token_type"] == TOKEN_TYPE[0]:
            request_data.update({ "device_id" : generate_unique_device_id() })
     
        new_device = Device(**request_data)
        db.session.add(new_device)
        db.session.commit()
        device_data = device_schema.dump(new_device)
        return jsonify({"message": f"Device {device_data["uuid"]} created successfully."}), 201

    except SQLAlchemyError as error:
        db.session.rollback()
        return jsonify({"error": "Error validating data."}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error in processing data."}), 400
    

# Route to get all devices
@device_routes.route("/list/", methods=["GET"])
@is_user_admin_user
def get_devices():
    """
    Get a list of all devices.

    Returns:
        json: A list of devices in json format.
    """
    # Fetch all devices from the database
    devices = Device.query.all()
    
    # Return the list of devices
    return jsonify(devices_schema.dump(devices)), 200 


# Route to get a device by uuid
@device_routes.route("/<string:uuid>/", methods=["GET"])
@is_user_active
def get_device(uuid):
    """
    Get a device by uuid.

    Args:
        uuid (str): The uuid of the device.

    Returns:
        json: Device details in json format.
    """
    user = jwt_validation()
    if not Device.query.filter_by(user_uuid=user.uuid).first():
        return jsonify({"error": "Unauthorized to get device details."}), 400
    
    device = get_by_uuid(uuid, Device)
    if not device:
        return jsonify({"error": "Device record not found."}), 400
    
    # Return the device details
    return jsonify({"details": device_schema.dump(device)}), 200


# Route to update a device by uuid
@device_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_active
def update_device(uuid):
    """
    Update a device record by UUID.

    Args:
        uuid (str): The unique identifier of the device to be updated.

    Returns:
        JSON response containing a success message and the updated device data if the update is successful,
        or an error message if the device is not found or the request is invalid.
    """
    # Get the incoming JSON data from the request
    data = request.get_json()
    user = jwt_validation()
    if not Device.query.filter_by(user_uuid=user.uuid).first():
        return jsonify({"error": "Unauthorized to update device details."}), 400
    
    # Fetch the device record from the database using the provided UUID
    device = Device.query.filter_by(uuid=uuid).first()
    if not device:
        return jsonify({"error": "Device record not found."}), 400

    # Check if 'fcm_token' is present in the data
    if "fcm_token" not in data:
        return jsonify({"error": "fcm_token is required."}), 400

    # Capitalize 'token_type' if it exists in the update data
    if "token_type" in data:
        data["token_type"] = data["token_type"].upper()

    # Validate the incoming data against the device schema
    errors = device_schema.validate(data, partial=True)
    if errors:
        return jsonify({"errors": errors}), 400

    try:
        # Update the device record with the validated data
        device_data = update(device, data)
        return jsonify({"message": "Device updated successfully.", "device": device_schema.dump(device_data)}), 200

    except SQLAlchemyError as e:
        # Roll back the session in case of an SQLAlchemy error
        db.session.rollback()
        return jsonify({"error": str(e)}), 400
    

# # Route to delete a device by uuid
@device_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_active
def delete_device(uuid):
    """
    Endpoint to delete a device record based on the provided UUID.

    Args:
        uuid (str): The unique identifier of the device to be deleted.

    Returns:
        JSON response containing a success message if the record is successfully deleted,
        or an error message if the record is not found or an exception occurs.
    """
    try:
        user = jwt_validation()
        if not Device.query.filter_by(user_uuid=user.uuid).first():
            return jsonify({"error": "Unauthorized to delete device."}), 400
        
        device_data = get_by_uuid(uuid, Device)
        if not device_data:
            return jsonify({"error": "Device record not found."}), 400
        
        # Delete the device record
        delete(device_data)
        # Return a success message if the record is successfully deleted
        return jsonify({"details": "Device record deleted successfully."}), 204
    
    except Exception as e:
        # Log the exception and return an error message
        return jsonify({"error": str(e)}), 400
    
    
@device_routes.post('/notifications/')
@is_user_admin_user
def send_admin_notification():
    """
    Send a notification to all devices matching the provided filters.

    The request body should contain the following fields:
    - per_page (int): Number of notifications to retrieve per page (default: 10)
    - page (int): Page number (default: 1)
    - order (bool): Indicates whether to order the notifications by created_at in descending order (default: False)
    - filters (dict): A dictionary of filters to apply to the notifications

    Returns:
        JSON response containing the filtered notifications, or an error message if deserialization fails.
    """
    try:
        from app.fcm.send_notification import get_notification_with_filters
        notification_filters = {}

        # Deserialize the incoming request data
        notification_schema = NotificationSchema()
        notification_data = request.get_json()
        per_page = notification_data.pop('per_page', 10)
        page = notification_data.pop('page', 1)
        if notification_data:
            # Validate the incoming data against the device schema
            notification_data = notification_schema.load(notification_data)
            notification_filters = {key: value for key, value in notification_data.items() if key != 'order'}

        # Retrieve notifications with the specified filters and ordering
        return get_notification_with_filters(filters=notification_filters, order_desc=notification_data.get('order', False), per_page=per_page, page=page)  

    except ValidationError as e:
        # Return validation error messages if deserialization fails
        return jsonify({"error": "Invalid data", "messages": e.messages}), 400