import base64, hashlib, os, time
from jose import jwe
from flask_jwt_extended import JWTManager
from flask_jwt_extended import decode_token
from flask import request, jsonify, json
from werkzeug.exceptions import Unauthorized

def configure_jwt(app):
    """Initialize the JWTManager extension"""
    jwt = JWTManager(app)
    return jwt

def decode_jwt_token(token):
    """
    Decode JWT token and return the payload.
    If the token is invalid, raises Unauthorized error.
    """
    try:
        decoded_token = decode_token(token)
        # print(decoded_token)
        return decoded_token
    except Exception as e:
        raise Unauthorized(description="Invalid or expired token.")

def jwt_validation():
    """
    Custom decorator to require JWT authentication.
    Ensures the JWT token is provided and validates the user.
    """
    from app.user.models import User, BlacklistToken

    auth_header = request.headers.get("Authorization")
    if not auth_header:
        return {"error": "No token provided"}

    try:
        token = auth_header.split(" ")[-1]
        blacklist_entry = BlacklistToken.query.filter_by(token=token).first() 
        if blacklist_entry:
            return jsonify({"error": "Invalid token or expired token."}), 400

        secret_key = os.environ.get("JWT_KEY")
        encrypted_token = base64.urlsafe_b64decode(token)
        decrypted_payload = jwe.decrypt(encrypted_token, hashlib.sha256(secret_key.encode()).digest())
        token_data = json.loads(decrypted_payload.decode("utf-8"))
        
        exp = token_data.get("exp")
        current_time = int(time.time())
        is_expired = current_time > exp
        if is_expired:
            return jsonify({"error": "Token is expired."}), 401
        
        user_uuid = token_data.get("uuid")
        email = token_data.get("email")
        user_type = token_data.get("user_type")
        user = User.query.filter_by(uuid=user_uuid, email=email, user_type=user_type).first()
        return user

    except Exception:
        return {"error": "Invalid token"}
