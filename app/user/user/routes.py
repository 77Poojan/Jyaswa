import base64, hashlib, logging, os
from datetime import datetime, timedelta
from jose import jwe

from app.business_listing.models import BusinessListing
from app.shared.utils import apply_order_by
from app.stripe_payment.utils import retrieve_payment_info
from app.user.models import BlacklistToken, UserRating

from app.user import (
    User,
    UserSchema,
    is_user_active,
    generate_reset_token,
    generate_otp_uuid,
    generate_unique_otp,
)
from app.user.schema import UserDetailSchema, UserUpdateSchema
from app.user.utils import (
    authenticate_google_user,
    resend_otp_verification,
    authenticate_apple_user,
)
from app.user.constants import USER_TYPE

from app.shared import db, send_email, VARIABLES, paginate_result
from app.shared.crud import get_by_uuid, update
from app.shared.jwt import jwt_validation
from app.tasks.tasks import release_new_user_otp

from flask import json, request, Blueprint, jsonify
from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash, check_password_hash
from marshmallow import ValidationError
from sqlalchemy import func


# # Create a Blueprint for user related routes
user_routes = Blueprint("user", __name__)

# Configure logger
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# # Route for user registration
@user_routes.post("/register/")
def register_user():
    """
    Registers a new user with the given data.

    Request body:
    {
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@example.com",
        "password": "password123",
        "user_type": "USER",
        "phone_number": "1234567890"
    }

    Returns:
        A success message and the user data on successful registration,
        or an error message if validation fails.
    """
    try:
        # Get the request data
        data = request.get_json()

        # Create a schema for the user data
        schema = UserSchema()

        # Validate the user data
        user_data = schema.load(data)

        # Create a new user with the validated data
        user = schema.create_user(user_data)

        # Return a success message and the user data
        return jsonify({"details": "User registered successfully!"}), 201

    except ValidationError as ve:
        # Return an error message if the validation fails
        return jsonify({"error": str(ve)}), 400

    except Exception as e:
        # Return an error message if there is an error creating the user record
        return jsonify({"error": "Error creating user record."}), 400


# # Route for user login
@user_routes.post("/login/")
def login():
    """
    Handles user login with email and password.

    Request body:
    {
        "email": "john.doe@example.com",
        "password": "password123"
    }

    Returns:
        An access token for successful login, or an error message if credentials are invalid.
    """
    data = request.get_json()
    email = data.get("email").lower()
    password = data.get("password")

    if not email or not password:
        return (
            jsonify({"error": "Both email and password are required for login."}),
            400,
        )

    user = User.query.filter_by(email=email, user_verified=True).first()
    if not user:
        return jsonify({"error": "User not found or user is not verified."}), 400

    if user.check_password(password):
        user.is_active = True
        secret = os.getenv("JWT_KEY")

        # Prepare the payload for encryption
        token_payload = {
            "is_active": True,
            "email": user.email,
            "uuid": str(user.uuid),
            "user_type": user.user_type,
            "exp": int(
                (datetime.now() + timedelta(days=1)).timestamp()
            ),  # expiry in UNIX timestamp
        }

        # Convert the secret to a 256-bit key
        encryption_key = hashlib.sha256(secret.encode()).digest()

        # Convert the payload to a JSON string and then encode it to bytes
        payload_bytes = json.dumps(token_payload).encode("utf-8")

        # Encrypt the payload
        encrypted_token = jwe.encrypt(
            payload_bytes, encryption_key, encryption="A256GCM"
        )
        access_token_str = base64.urlsafe_b64encode(encrypted_token).decode("utf-8")
        db.session.commit()
        return jsonify({"access_token": access_token_str}), 200

    return jsonify({"error": "Invalid credentials."}), 400


# # Route for google user login
@user_routes.post("/google-login/")
def google_login():
    """
    Handles user login with Google ID token.

    Request body:
    {
        "google_id_token": "<google id token>",
    }

    Returns:
        An access token for successful login, or an error message if credentials are invalid.
    """
    data = request.get_json()
    google_id_token = data.get("google_id_token")
    if not google_id_token:
        # Return an error message if the Google ID token is not provided
        return jsonify({"error": "Google ID is required."}), 400

    # Authenticate the user with the Google ID token
    return authenticate_google_user(google_id_token)


# # Route for apple user login
@user_routes.post("/apple-login/")
def apple_login():
    """
    Handles user login with Apple ID token.

    Request body:
    {
        "apple_id_token": "<apple id token>",
        "client_id": "<client id>"
    }

    Returns:
        An access token for successful login, or an error message if credentials are invalid.
    """
    data = request.get_json()
    apple_id_token = data.get("apple_id_token")
    client_id = data.get("client_id")
    if not apple_id_token:
        return jsonify({"error": "Apple ID token is required."}), 400

    return authenticate_apple_user(apple_id_token, client_id)


# # Route for user logout
@user_routes.post("/logout/")
@is_user_active
def logout_user():
    """
    Logs the user out. JWT tokens are stateless, so we simply instruct the client
    to remove the JWT token.

    Returns:
        A success message if the user is successfully logged out, or an error
        message if the user does not exist or is already logged out.
    """
    user = jwt_validation()
    user = User.query.filter_by(
        uuid=user.uuid, email=user.email, user_type=user.user_type
    ).first()

    if user and user.is_active:
        user.is_active = False
        auth_header = request.headers.get("Authorization")
        if auth_header:
            token = auth_header.split(" ")[-1]

            # Check if the token already exists in the blacklist
            blacklist_entry = BlacklistToken.query.filter_by(token=token).first()
            if not blacklist_entry:
                new_entry = BlacklistToken(token=token)
                db.session.add(new_entry)
            else:
                pass

        db.session.commit()
        return jsonify({"details": "Successfully logged out."}), 200

    return jsonify({"details": "User does not exist or is already logged out."}), 400


# # Route for user otp verification
@user_routes.route("/verify-otp/<string:otp_uuid>/", methods=["POST"])
def verify_otp(otp_uuid):
    """
    Verify OTP for a user.

    Request body:
    {
        "otp": "12345"
    }

    Parameters:
        otp_uuid (str): The UUID associated with the OTP.

    Returns:
        JSON response with success message if OTP is valid,
        or error message if invalid or expired.
    """
    # Parse the request data
    data = request.get_json()
    otp = data.get("otp")

    # Retrieve the user based on the otp_uuid
    user = User.query.filter_by(otp_uuid=otp_uuid).first()

    # Check if user exists
    if not user:
        return jsonify({"error": "Invalid or expired OTP."}), 400

    # Check if user is already verified or OTP is skipped
    if user.user_verified or user.skip_otp:
        return jsonify({"details": "User is already verified."}), 400

    # Verify if the provided OTP matches
    if user.otp == otp:
        # Invalidate the OTP and mark user as verified
        user.otp_uuid = None
        user.otp_task_id = None
        user.email_verified = True
        user.user_verified = True
        db.session.commit()

        # Revoke the OTP task
        from app import create_app

        app, celery, mail = create_app()
        celery.control.revoke(user.otp_task_id, terminate=True, signal="SIGTERM")

        return jsonify({"details": "OTP verified successfully!"}), 200

    # Return error if OTP does not match
    return jsonify({"error": "Invalid or expired OTP."}), 400


# # Route to resend otp
@user_routes.post("/resend-otp/")
def resend_otp():
    """
    Route to resend OTP verification code to user's email.

    Request body:
    {
        "email": "user@example.com"
    }

    Returns:
        A success message if OTP is resent, or an error message if there is an issue.
    """
    try:
        # Parse request data
        data = request.get_json()
        email = data.get("email")

        if not email:
            # Return error if email is not provided
            return jsonify({"error": "Email is required"}), 400

        # Retrieve the user based on email
        user = User.query.filter_by(email=email).first()

        if not user:
            # Return error if user is not found
            return jsonify({"error": "User not found"}), 404

        # Check if user's email is already verified
        if user.email_verified:
            # Return message if email is already verified
            return jsonify({"message": "Email is already verified"}), 400

        # Generate new OTP and UUID for the user
        user.otp = generate_unique_otp()
        user.otp_uuid = generate_otp_uuid()

        # Schedule task to release OTP after expiration time
        task = release_new_user_otp.apply_async(
            args=(user.id,), countdown=VARIABLES["NEW_USER_OTP_EXPIRE_TIME"]
        )
        user.otp_task_id = task.id

        # Send OTP verification email to the user
        resend_otp_verification(None, user)

        # Commit changes to the database
        db.session.commit()

        # Return success message with OTP expiration time
        return (
            jsonify(
                {
                    "message": "OTP has been resent to your email",
                    "otp_expires_in_minutes": VARIABLES["NEW_USER_OTP_EXPIRE_TIME"]
                    / 60,
                }
            ),
            200,
        )

    except Exception as e:
        # Rollback database changes in case of an exception
        db.session.rollback()
        # Return error message
        return jsonify({"error": f"Failed to resend OTP: {str(e)}"}), 500


# # Route for change password
@user_routes.route("/change-password/", methods=["POST"])
@is_user_active
def change_password():
    """
    Change user's password using the old password.

    Request body:
    {
        "old_password": "oldpass123",
        "new_password": "newpass456"
    }

    Returns:
        A success message if password is changed, or an error message if invalid.

    :raises Unauthorized: If the user is not active or the JWT is invalid.
    :raises ValueError: If the old password is incorrect or the new password is empty.
    """
    try:
        data = request.get_json()
        old_password = data.get("old_password")
        new_password = data.get("new_password")

        if not old_password or not new_password:
            # Return error if either old or new password is not provided
            return jsonify({"error": "Both old and new passwords are required."}), 400

        user = jwt_validation()

        if not user:
            # Return error if user is not found
            return jsonify({"error": "User not found."}), 404

        # Check if old password is correct
        if not check_password_hash(user.password, old_password):
            # Return error if old password is incorrect
            return jsonify({"error": "Incorrect old password."}), 400

        # Update user's password
        user.password = generate_password_hash(new_password)
        if user.is_active:
            user.is_active = False
            auth_header = request.headers.get("Authorization")
            if auth_header:
                token = auth_header.split(" ")[-1]

                # Check if the token already exists in the blacklist
                blacklist_entry = BlacklistToken.query.filter_by(token=token).first()
                if not blacklist_entry:
                    new_entry = BlacklistToken(token=token)
                    db.session.add(new_entry)
                else:
                    return jsonify({"details": "Token is already blacklisted."}), 400

        db.session.commit()

        # Return success message
        return jsonify({"details": "Password changed successfully!"}), 200
    except Exception as e:
        # Rollback database changes in case of an exception
        db.session.rollback()
        # Return error message
        return (
            jsonify({"error": f"Failed to change password for user {user.uuid}"}),
            400,
        )


# # Route for request password reset
@user_routes.post("/request-password-reset/")
def password_reset():
    """
    Handle password reset request.

    Request body:
    {
        "email": "user@example.com"
    }

    Returns:
        JSON response with a success message if the reset instructions are sent,
        or an error message if the request is invalid.
    """
    # Parse request data
    data = request.get_json()
    email = data.get("email")

    # Validate email presence in request
    if not email:
        return jsonify({"error": "Email is required."}), 400

    # Fetch user by email
    user = User.query.filter_by(email=email).first()
    if not user:
        return jsonify({"error": "No user found with this email address."}), 400

    # Generate password reset token
    reset_token = generate_reset_token()
    user.password_reset_token = reset_token
    user.password_reset_token_time = datetime.now()

    # Schedule task to release password reset token after expiration
    from app.tasks.tasks import release_password_reset_token

    task = release_password_reset_token.apply_async(
        args=(user.id,), countdown=VARIABLES["PASSWORD_RESET_LINK_TIME"]
    )
    user.password_reset_task_id = task.id

    # Commit changes to the database
    db.session.commit()

    # Construct password reset link
    reset_link = VARIABLES["HOST"] + f"/forget-password/reset-password/{reset_token}/"

    # Send password reset email
    send_email(
        recipients_list=user.email,
        subject="Password Reset Instructions",
        body=f"Click the following link to reset your password: {reset_link}\n"
        f"This link will expire in {VARIABLES['PASSWORD_RESET_LINK_TIME']/60} minute(s).",
    )

    # Return success message
    return (
        jsonify(
            {"details": "Password reset instructions have been sent to your email."}
        ),
        200,
    )


# # Route to reset password
@user_routes.post("/reset-password/<string:reset_token>/")
def reset_password(reset_token):
    """
    Endpoint to reset the user's password using a valid reset token.

    Request body:
    {
        "new_password": "newpass123",
        "confirm_password": "newpass123"
    }

    Parameters:
        reset_token (str): The token used to reset the password.

    Returns:
        JSON response with a success message and new access token if password is reset,
        or an error message if the request is invalid or token is expired.
    """
    data = request.get_json()
    new_password = data.get("new_password")
    confirm_password = data.get("confirm_password")

    # Check if both new password and confirm password are provided
    if not new_password or not confirm_password:
        return (
            jsonify({"error": "Both new password and confirm password are required."}),
            400,
        )

    # Ensure the new password and confirm password match
    if new_password != confirm_password:
        return (
            jsonify({"error": "New password and confirm password do not match."}),
            400,
        )

    # Retrieve user using the reset token
    user = User.query.filter_by(password_reset_token=reset_token).first()
    if not user:
        return jsonify({"error": "Invalid or expired reset token."}), 400

    # Set the new password and clear the reset token details
    user.set_password(new_password)
    user.password_reset_token = None
    user.password_reset_token_time = None

    # Revoke any scheduled task for the reset token if exists
    if user.password_reset_task_id:
        from app import create_app

        app, celery, mail = create_app()
        celery.control.revoke(
            user.password_reset_task_id, terminate=True, signal="SIGTERM"
        )
        user.password_reset_task_id = None

    # Send confirmation email to the user
    send_email(
        recipients_list=user.email,
        subject="Password Reset Successful",
        body="Your password has been successfully reset. "
        "If you did not perform this action, please contact Jyaswa support immediately.",
    )

    # Generate new access token for the user
    additional_claims = {"uuid": str(user.uuid), "user_type": user.user_type}
    access_token = create_access_token(
        identity=user.email,
        additional_claims=additional_claims,
        expires_delta=timedelta(days=30),
    )

    # Commit changes to the database
    db.session.commit()

    # Return success message and new access token
    return (
        jsonify(
            {
                "details": "Password has been reset successfully!",
                "access_token": access_token,
            }
        ),
        200,
    )


@user_routes.get("/agents/")
def agent_list():
    """
    Endpoint to retrieve a list of agents.

    Returns:
        JSON response containing a list of agents with their UUID and email,
        or an error message if the request fails.
    """
    try:
        # Fetch all users with user_type set to AGENT
        agents = User.query.filter_by(user_type=USER_TYPE[1]).all()

        # Extract UUID and email for each agent
        agent_names = [{"uuid": agent.uuid, "email": agent.email} for agent in agents]

        # Return the list of agents
        return jsonify({"details": agent_names}), 200

    except Exception as e:
        # Log and return an error message in case of exception
        return jsonify({"error": "Error listing agent user record."}), 400


# # Route for agent overview
@user_routes.get("/agents/overview/")
def agent_overview():
    """
    Endpoint to retrieve a list of agents with their name, email, image,
    rating, and location. The results can be filtered by name, sorted by
    rating or created date, and paginated.

    Query Parameters:
        search (str): General search string
        order_by (str): Sort by rating or created date (default: rating)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)

    Returns:
        JSON response containing a list of agents with their UUID, email,
        image, name, rating, and location, or an error message if the
        request fails.
    """
    try:
        # Get search parameters
        search = request.args.get("search", "").strip()
        order_by = request.args.get("order_by", None)
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 10, type=int)

        # Base query
        query = User.query.filter_by(user_type=USER_TYPE[1])

        # Apply general search if provided
        if search:
            # Split search terms and create individual filters
            search_terms = search.split()
            search_filters = []

            for term in search_terms:
                search_filters.append(
                    db.or_(
                        User.first_name.ilike(f"%{term}%"),
                        User.last_name.ilike(f"%{term}%"),
                        User.email.ilike(f"%{term}%"),
                        User.city.ilike(f"%{term}%"),
                    )
                )

            # Combine all filters with AND
            if search_filters:
                query = query.filter(db.and_(*search_filters))

        # Apply sorting
        if order_by == "rating":
            query = query.order_by(User.average_rating.desc())
        elif order_by == "created_at":
            query = query.order_by(User.created_at.asc())
        else:
            query = query.order_by(User.average_rating.desc(), User.created_at.asc())

        # Get paginated results
        agents = query.all()

        # Extract required fields from each agent
        agent_names = [
            {
                "uuid": agent.uuid,
                "email": agent.email,
                "image": agent.profile_image,
                "name": f"{agent.first_name} {agent.last_name}",
                "rating": agent.average_rating,
                "location": agent.city,
            }
            for agent in agents
        ]

        # Return the list of agents
        return jsonify(paginate_result(agent_names, page, per_page)), 200

    except Exception as e:
        # Log and return an error message in case of exception
        return (
            jsonify({"error": "Error listing agent user record.", "message": str(e)}),
            400,
        )


# # Specific agent details
@user_routes.route("/agents/<string:uuid>/", methods=["GET"])
def get_agent(uuid):
    """
    Endpoint to retrieve details of a specific agent by UUID.

    Parameters:
        uuid (str): The UUID of the agent to retrieve.

    Returns:
        JSON response containing agent details if found, or an error message if not found.
    """
    try:
        # Query to fetch the agent with the given UUID and of type AGENT
        agent = User.query.filter_by(uuid=uuid, user_type=USER_TYPE[1]).first()

        # If agent is not found, return an error message
        if not agent:
            return jsonify({"error": "Agent not found."}), 400

        # Calculate total number of ratings for the agent
        total_ratings = (
            db.session.query(func.count(UserRating.id))
            .filter(UserRating.agent_id == agent.id)
            .scalar()
        )

        # If agent is found, return their details
        return (
            jsonify(
                {
                    "details": {
                        "uuid": agent.uuid,
                        "image": agent.profile_image,
                        "email": agent.email,
                        "first_name": agent.first_name,
                        "last_name": agent.last_name,
                        "address": agent.city,
                        "website": agent.website,
                        "biography": agent.biography,
                        "phone_number": agent.phone_number,
                        "average_rating": (
                            round(float(agent.average_rating), 1)
                            if agent.average_rating
                            else 0.0
                        ),
                        "total_ratings": total_ratings if total_ratings else 0,
                    }
                }
            ),
            200,
        )

    except Exception as e:
        return jsonify({"error": "Error retrieving agent user record."}), 400


# # Route to add business to wishlist
@user_routes.post("/add-wishlist/")
def add_to_wishlist():
    """
    Add a business to a user's wishlist.

    Args:
        user_uuid (str): The UUID of the user.
        business_uuid (str): The UUID of the business.

    Returns:
        A JSON response with either a success message or an error message.
    """
    data = request.get_json()

    # Check if the request body is empty or missing required parameters
    if not data or "user_uuid" not in data or "business_uuid" not in data:
        return jsonify({"error": "Missing user_uuid or business_uuid."}), 400

    user_uuid = data["user_uuid"]
    business_uuid = data["business_uuid"]

    # Retrieve the user and business from the database
    user = db.session.query(User).filter_by(uuid=user_uuid).first()
    business = db.session.query(BusinessListing).filter_by(uuid=business_uuid).first()

    # If the user and business are found, add the business to the user's wishlist
    if user and business:
        user.wishlisted_businesses.append(business)
        db.session.commit()
        return jsonify({"message": "Business added to wishlist successfully."}), 201
    else:
        return jsonify({"error": "User or Business not found."}), 400


@user_routes.delete("/remove-wishlist/")
def remove_from_wishlist():
    """
    Remove a business from a user's wishlist.

    Args:
        user_uuid (str): The UUID of the user.
        business_uuid (str): The UUID of the business.

    Returns:
        A JSON response with either a success message or an error message.
    """
    try:
        data = request.get_json()
        user_uuid = data["user_uuid"]
        business_uuid = data["business_uuid"]

        # Check if the required parameters are present
        if not user_uuid or not business_uuid:
            return jsonify({"error": "Missing user_uuid or business_uuid."}), 400

        # Retrieve the user and business from the database
        user = db.session.query(User).filter_by(uuid=user_uuid).first()
        business = (
            db.session.query(BusinessListing).filter_by(uuid=business_uuid).first()
        )

        # Check if the user and business are found
        if not user or not business:
            return jsonify({"error": "User or Business not found."}), 404

        # Remove the business from the user's wishlist if it's present
        if business in user.wishlisted_businesses:
            user.wishlisted_businesses.remove(business)
            db.session.commit()
            return (
                jsonify({"message": "Business removed from wishlist successfully."}),
                204,
            )
        else:
            return (
                jsonify({"error": "Business listing not found in user's wishlist."}),
                400,
            )

    except Exception as e:
        # Log the exception and return an error message
        return jsonify({"error": f"An error occurred: {str(e)}"}), 400


@user_routes.get("/wishlist/")
def business_wishlist():
    """
    Get the wishlist of a user.

    Args:
        None

    Returns:
        A JSON response with the UUID and name of each business in the user's wishlist.
    """
    try:
        user = jwt_validation()
        if not user:
            # Return an error message if the user is not found
            return jsonify({"error": "User not found."}), 400

        # Get the wishlisted businesses for the user
        business_listings = user.wishlisted_businesses
        business_ids = [
            {"uuid": listing.uuid, "name": listing.name}
            for listing in business_listings
        ]

        # Return the wishlist
        return jsonify({"details": business_ids}), 200

    except Exception as e:
        return jsonify({"error": f"Error listing business wishlist records."}), 400


@user_routes.get("/check/wishlist/<string:uuid>/")
def check_business_wishlist(uuid):
    """
    Get the wishlist of a user.

    Args:
        None

    Returns:
        A JSON response with the UUID and name of each business in the user's wishlist.
    """
    try:
        user = jwt_validation()
        if not user:
            # Return an error message if the user is not found
            return jsonify({"error": "User not found."}), 400

        # Get the wishlisted businesses for the user
        in_wishlist = any(
            listing.uuid == uuid for listing in user.wishlisted_businesses
        )

        # Return the wishlist
        return jsonify({"in_wishlist": in_wishlist}), 200

    except Exception as e:
        return jsonify({"error": f"Error checking business wishlist records."}), 400


# @user_routes.get("/wishlist-detail/")
# def business_wishlist_detail():
#     """
#     Retrieve detailed information about the businesses in the user's wishlist.

#     Returns:
#         JSON response with detailed information about each business in the wishlist,
#         including UUID, name, primary image URL (if any), creation date, price, and status flags.
#     """
#     try:
#         user = jwt_validation()
#         if not user:
#             # Return an error message if the user is not found
#             return jsonify({"error": "User not found."}), 400

#         # Retrieve the wishlisted businesses for the user
#         business_listings = user.wishlisted_businesses
#         business_ids = [{
#             "uuid": listing.uuid,
#             "name": listing.name,
#             # Get the primary image URL if it exists, otherwise None
#             "image": next((img.url for img in listing.images if img.is_primary), None),
#             "created_at": listing.created_at,
#             "price": listing.price,
#             "is_active": listing.is_active,
#             "is_expired": listing.is_expired
#         } for listing in business_listings]

#         # Return the detailed wishlist information
#         return jsonify({"details": business_ids}), 200

#     except Exception as e:
#         # Return an error message if an exception occurs
#         return jsonify({"error": f"Error listing business wishlist record: {str(e)}"}), 400


@user_routes.get("/wishlist-detail/")
def business_wishlist_detail():
    """
    Retrieve detailed information about the businesses in the user's wishlist
    with search, filtering, and pagination.

    Query Parameters:
        search (str): Search string for business name
        order_by (str): Sort by created_at (default: created_at)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)
    """
    try:
        user = jwt_validation()
        if not user:
            return jsonify({"error": "User not found."}), 400

        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        # Base query - start with wishlisted businesses
        # Convert the relationship to a SQLAlchemy query
        query = BusinessListing.query.filter(
            BusinessListing.id.in_([b.id for b in user.wishlisted_businesses])
        )

        # Apply search filter if provided
        if search:
            query = query.filter(
                db.or_(
                    BusinessListing.name.ilike(f"%{search}%"),
                    BusinessListing.description.ilike(f"%{search}%"),
                )
            )

        # Apply ordering
        valid_fields = ["created_at", "name"]
        query = apply_order_by(query, order_by, BusinessListing, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        business_listings = query.all()

        # Format business data
        business_data = [
            {
                "uuid": listing.uuid,
                "name": listing.name,
                "image": next(
                    (img.url for img in listing.images if img.is_primary), None
                ),
                "created_at": listing.created_at,
                "price": listing.price,
                "is_active": listing.is_active,
                "is_expired": listing.is_expired,
                "category": listing.category.name if listing.category else None,
            }
            for listing in business_listings
        ]

        # Apply pagination
        paginated_result = paginate_result(business_data, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return jsonify({"error": "Error retrieving business wishlist"}), 400


# # Route to purchase package for user
@user_routes.post("/package/purchase/")
@is_user_active
def purchase_package():
    """
    Endpoint to allow a user to purchase a package.

    Returns:
        JSON response with a success message if the package is purchased successfully,
        or an error message if the package could not be purchased.
    """

    from app.user.models import Package

    try:
        user = jwt_validation()
        data = request.get_json()

        if not user:
            return jsonify({"error": "User not found."}), 400

        if not "session_id" in data:
            return jsonify({"error": "Session ID not provided."}), 400

        session_id = data.get("session_id")
        stripe_data = retrieve_payment_info(session_id)

        if stripe_data.get("payment_status") != "paid":
            return jsonify({"error": "Payment not completed."}), 400

        if stripe_data.get("customer_id") != user.uuid:
            return jsonify({"error": "Stripe customer does not match user."}), 400

        package = Package.query.filter_by(
            uuid=stripe_data.get("package"), is_active=True
        ).first()

        if not package:
            return jsonify({"error": "Package not found or inactive."}), 400

        if user.package_id:
            return jsonify({"error": "User already has a package."}), 400

        user.package_id = package.id
        user.is_member = True
        db.session.commit()
        return jsonify({"message": "Package purchased successfully."}), 200

    except Exception as error:
        db.session.rollback()
        return (
            jsonify(
                {
                    "error": f"An error occurred while processing the purchase: {str(error)}"
                }
            ),
            400,
        )


@user_routes.post("/device/")
def save_device_info():
    """
    Endpoint to save the device information.

    Expects a JSON request body containing 'fcm_token' and 'device_id'.

    Returns:
        JSON response with a success message if the data is valid,
        or an error message if required fields are missing.
    """
    data = request.get_json()

    # Extract FCM token and device ID from the request body
    fcm_token = data.get("fcm_token")
    device_id = data.get("device_id")

    # Validate that both FCM token and device ID are provided
    if not fcm_token or not device_id:
        return jsonify({"error": "FCM token or device ID is missing"}), 400

    # Log the received device information for debugging purposes
    print(f"Received FCM Token: {fcm_token}, Device ID: {device_id}")

    # Return a success message if device information is valid
    return jsonify({"message": "Device info saved successfully!"}), 200


# # Route to update a user record by uuid
@user_routes.patch("/update/<string:uuid>/")
@is_user_active
def update_user(uuid):
    """
    Endpoint to update a user record based on the provided UUID.

    Expects a JSON request body containing the updated user information.

    Requires the user to be authenticated and authorized to update the record.
    Admins have access to update any user record, while users can only update their own record.

    Returns:
        JSON response with the updated user information if the request is valid,
        or an error message if the request is invalid or the user is unauthorized.
    """
    try:
        user_to_update = get_by_uuid(uuid, User)
        if not user_to_update:
            return jsonify({"error": f"User {uuid} not found."}), 400

        current_user = jwt_validation()
        if not current_user:
            return jsonify({"error": "User not authenticated."}), 401

        # Authorization check: Admin OR user updating their own record
        if not current_user.id == user_to_update.id:
            return jsonify({"error": "User is unauthorized to update record."}), 401

        data = request.get_json()
        schema = UserUpdateSchema()
        user_data = schema.load(data, partial=True)
        updated_user = update(user_to_update, user_data)

        return jsonify({"details": schema.dump(updated_user)}), 200

    except ValidationError as e:
        # Rollback the transaction in case of validation error
        db.session.rollback()
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        # Rollback the transaction in case of any other error
        db.session.rollback()
        return jsonify({"error": "An error occurred while updating user record."}), 500


# # Route to get specific user
@user_routes.get("/details/")
def get_user():
    """
    Retrieve the details of the currently authenticated user.

    Returns:
        JSON response containing user details if the user is authenticated,
        or an error message if the user is not found or an exception occurs.
    """
    try:
        # Validate the user's JWT token and retrieve the user object
        user = jwt_validation()
        if not user:
            # Return an error message if the user is not found
            return jsonify({"details": "user not found"}), 400

        # Serialize the user object using the UserDetailSchema
        schema = UserDetailSchema()
        data = schema.dump(user)

        # Return the serialized user data in the response
        return jsonify({"details": data}), 200

    except Exception as e:
        # Log the exception and return an error message
        return jsonify({"error": "Error retrieving user data"})


# # Route to verify token
@user_routes.post("/verify-token/")
def verify_token():
    """
    Verifies if the provided JWT token is valid and returns user information

    Headers required:
        Authorization: JWT <token>

    Returns:
        200: Valid token with user details
        401: Invalid or expired token

    :return: JSON response with user details if the token is valid or an error message
    """
    try:
        # Validate the user's JWT token and retrieve the user object
        user = jwt_validation()
        if not user:
            # Return an error message if the user is not found
            return jsonify({"error": "Invalid token or user not found"}), 401

        # Return user details if the token is valid
        return (
            jsonify(
                {
                    "details": {
                        "uuid": user.uuid,
                        "email": user.email,
                        "user_type": user.user_type,
                        "is_active": user.is_active,
                        "is_verified": user.user_verified,
                    },
                    "message": "Token is valid",
                }
            ),
            200,
        )

    except Exception as e:
        # Log the exception and return an error message
        return jsonify({"error": "Error verifying token"}), 400
