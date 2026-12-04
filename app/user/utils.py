import base64, hashlib, os, jwt, secrets
import requests as req

from jose import jwe
from app.user import User, SOCIAL_AUTH, APPLE_PUBLIC_KEYS_URL
from app.shared import db, VARIABLES, send_email
from datetime import datetime, timedelta
from flask import  jsonify, json
from jwt.algorithms import RSAAlgorithm
from google.oauth2 import id_token
from google.auth.transport import requests
from werkzeug.security import generate_password_hash

def custom_login_reattempt_message(user):
    msg = dict()
    current_datetime = datetime.now()

    difference_datetime = (user.first_login_attempt_datetime + timedelta(minutes=VARIABLES["USER_ACTIVATION_DELAY_MIN"])) - current_datetime

    if difference_datetime.total_seconds() > 0:
        minute_value, second_value = divmod(difference_datetime.seconds, 60)

        if minute_value and minute_value > 0:
            msg[
                "total_failed_login_attempts"
            ] = f"Your account is disabled due to multiple failed login attempts. Please try again after {minute_value} minute(s)."

        elif minute_value == 0 and second_value > 0:
            msg[
                "total_failed_login_attempts"
            ] = f"Your account is disabled due to multiple failed login attempts. Please try again after {second_value} second(s)."
    return msg


def send_otp_verification(sender, user):
    try:
        subject = "Jyaswa OTP Code Verification"
        otp_uuid = str(user.otp_uuid)
        verification_url = VARIABLES["HOST"] + f"/user/verify-otp/{otp_uuid}/"
        expire_time = VARIABLES["NEW_USER_OTP_EXPIRE_TIME"]/60

        message = (
            f"Dear User,\n"
            f"Your OTP is: {user.otp}. Use this link {verification_url} for email verification valid for {expire_time} minute(s).\n"
            f"Thank you, \nJyaswa Team."
        )
        send_email(
            recipients_list=[user.email],
            subject=subject,
            body=message
        )
    
    except Exception as e:
        raise e
    
    
def resend_otp_verification(sender, user, verification_url=None):
    """
    Resend the OTP verification email.
    """
    try:
        otp_uuid = str(user.otp_uuid)
        verification_url = verification_url if verification_url else f"{VARIABLES['HOST']}/user/verify-otp/{otp_uuid}/"
        expire_time = VARIABLES["NEW_USER_OTP_EXPIRE_TIME"] / 60

        subject = "Jyaswa Resend OTP"
        message = (
            f"Dear User,\n\n"
            f"Your new OTP is: {user.otp}. Use this link {verification_url} for email verification valid for {expire_time:.0f} minute(s).\n\n"
            f"Thank you,\nJyaswa Team."
        )
    
        send_email(
            recipients_list=[user.email],
            subject=subject,
            body=message
        )

    except Exception as e:
        raise e


def authenticate_google_user(google_id_token):
    """
    Authenticate user with Google ID token.
    """
    try:
        google_user_info = id_token.verify_oauth2_token(
            google_id_token, requests.Request()
        )
    except Exception as e:
        return jsonify({"error": "Invalid Google token."}), 400

    if "email" not in google_user_info:
        return jsonify({"error": "Google token is missing email."}), 400

    data = {
        "email": google_user_info.get("email", ""),
        "first_name": google_user_info.get("given_name", ""),
        "last_name": google_user_info.get("family_name", ""),
        "email_verified": google_user_info.get("email_verified", True),
        "social_auth": SOCIAL_AUTH[0], 
        "user": User.query.filter_by(email=google_user_info.get("email")).first(),
    }
    return auth_user(data)
    

def get_apple_public_keys():
    """
    Fetch Apple's public keys used to verify ID tokens.
    """
    response = req.get(APPLE_PUBLIC_KEYS_URL)
    data = response.json()
    return data.get("keys", [])


def authenticate_apple_user(apple_id_token, client_id):
    """
    Authenticate user with Apple ID token.
    """
    try:
        apple_keys = get_apple_public_keys()
        header = jwt.get_unverified_header(apple_id_token)
        key = next((key for key in apple_keys if key["kid"] == header["kid"]), None)
        print(f"Apple key: {key}")
        if not key:
            return jsonify({"error": "Invalid Apple token (key mismatch)."}), 400

        rsa_key = RSAAlgorithm.from_jwk(key)
        apple_user_info = jwt.decode(
            apple_id_token,
            rsa_key,
            algorithms=["RS256"],
            audience=client_id,
            issuer="https://appleid.apple.com"
        )
        print(apple_user_info)
    except Exception as e:
        print(e)
        return jsonify({"error": "Invalid Apple token."}), 400

    email = apple_user_info.get("email", "")
    email_verified = apple_user_info.get("email_verified", True)
    sub = apple_user_info.get("sub", "") 

    if not email:
        return jsonify({"error": "Apple token is missing email."}), 400
    
    user = User.query.filter_by(email=email).first()
    data = {
        "email": email, 
        "email_verified": email_verified, 
        "user": user, 
        "social_auth": SOCIAL_AUTH[1]
    }
    return auth_user(data)
    

def auth_user(data):
    user = data["user"]
    first_name = data["first_name"] if "first_name" in data else None
    last_name = data["last_name"] if "last_name" in data else None
    
    if not user:
        user = User(
            email=data["email"],
            first_name= first_name,
            last_name= last_name,
            is_active=True,
            email_verified=data["email_verified"] or False,
            user_verified=True,
            skip_otp=True,
            social_auth=data["social_auth"],
        )
        db.session.add(user)
        random_password = secrets.token_urlsafe(10) + str(user.id)
        user.password = generate_password_hash(random_password)

        subject = "Welcome to Jyaswa"
        message = (
            f"Dear User,\n\n"
            f"Your account has been successfully created."
            f"Please use the password {random_password} to log in.\n\n"
            f"Best regards,\nJyaswa Team"
        )
        
        try:
            send_email(recipients_list=[user.email], subject=subject, body=message)
        except Exception as e:
            return jsonify({"error": "Failed to send email. Please try again."}), 400
        
    else: 
        user.is_active = True
    
    db.session.commit()
    
    secret = os.getenv("JWT_KEY")
    
    # Prepare the payload for encryption
    token_payload = {
        "is_active": user.is_active,
        "email": user.email,
        "uuid": str(user.uuid),
        "user_type": user.user_type,
        "exp": int((datetime.now() + timedelta(days=1)).timestamp())  # expiry in UNIX timestamp
    }
    
    # Convert the secret to a 256-bit key
    encryption_key = hashlib.sha256(secret.encode()).digest()
    
    # Convert the payload to a JSON string and then encode it to bytes
    payload_bytes = json.dumps(token_payload).encode('utf-8')

    # Encrypt the payload
    encrypted_token = jwe.encrypt(payload_bytes, encryption_key, encryption='A256GCM')
    access_token_str = base64.urlsafe_b64encode(encrypted_token).decode('utf-8')
    
    return jsonify({"access_token": access_token_str}), 200