import base64
import hashlib
import logging
import os
from datetime import datetime, timedelta

from flask import json, jsonify, request
from jose import jwe

from app.shared import db, VARIABLES
from app.tasks.tasks import release_admin_user_otp
from app.user.admin import user_admin_routes
from app.user.constants import USER_TYPE
from app.user.models import User
from app.user.schema import generate_otp_uuid, generate_unique_otp
from app.user.utils import resend_otp_verification


logger = logging.getLogger(__name__)


def revoke_celery_task(task_id):
    if not task_id:
        return

    try:
        from app import create_app

        app, celery, mail = create_app()
        celery.control.revoke(task_id, terminate=True, signal="SIGTERM")
    except Exception as exc:
        logger.warning("Failed to revoke Celery task %s: %s", task_id, exc)


def create_access_token(user):
    jwt_secret = os.getenv("JWT_KEY")
    if not jwt_secret:
        raise RuntimeError("JWT_KEY is not configured.")

    payload = {
        "is_active": True,
        "email": user.email,
        "uuid": str(user.uuid),
        "user_type": user.user_type,
        "exp": int((datetime.now() + timedelta(days=1)).timestamp()),
    }
    encryption_key = hashlib.sha256(jwt_secret.encode()).digest()
    payload_bytes = json.dumps(payload).encode("utf-8")
    encrypted_token = jwe.encrypt(payload_bytes, encryption_key, encryption="A256GCM")
    return base64.urlsafe_b64encode(encrypted_token).decode("utf-8")


@user_admin_routes.post("/request/login/")
def request_admin_login():
    try:
        data = request.get_json(silent=True) or {}
        email = data.get("email")
        if not email:
            return jsonify({"error": "Email is required."}), 400

        user = User.query.filter_by(
            email=email,
            user_type=USER_TYPE[2],
        ).first()
        if not user:
            return jsonify({"error": "User not found."}), 400

        revoke_celery_task(user.otp_task_id)

        user.otp = generate_unique_otp()
        user.otp_uuid = generate_otp_uuid()
        task = release_admin_user_otp.apply_async(
            args=(user.id,),
            countdown=VARIABLES["NEW_USER_OTP_EXPIRE_TIME"],
        )
        user.otp_task_id = task.id
        db.session.commit()

        verification_url = (
            f"{VARIABLES['ADMIN_HOST']}/login/verify-otp/{user.otp_uuid}/"
        )
        resend_otp_verification(None, user, verification_url)

        return jsonify({"details": "OTP has been sent to your email."}), 200
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to send OTP."}), 400


@user_admin_routes.post("/login/verify-otp/<string:otp_uuid>/")
def admin_login(otp_uuid: str):
    data = request.get_json(silent=True) or {}
    provided_otp = data.get("otp")

    user = User.query.filter_by(otp_uuid=otp_uuid).first()
    if not user:
        return jsonify({"error": "Invalid or expired OTP."}), 400

    if user.otp != provided_otp:
        return jsonify({"error": "Invalid or expired OTP."}), 400

    previous_task_id = user.otp_task_id
    user.otp_uuid = None
    user.otp_task_id = None
    user.otp = None
    user.email_verified = True
    user.user_verified = True
    user.is_active = True

    try:
        access_token = create_access_token(user)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Failed to log in."}), 400

    revoke_celery_task(previous_task_id)
    return jsonify({"access_token": access_token}), 200
