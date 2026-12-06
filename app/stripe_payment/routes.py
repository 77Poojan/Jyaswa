import base64
import hashlib
import json
import os
from decimal import Decimal, InvalidOperation

import stripe
from flask import Blueprint, jsonify, request
from jose import jwe
from marshmallow import ValidationError

from app.shared import jwt_validation
from app.stripe_payment.schema import PaymentSchema
from app.user.models import Package
from app.user.permissions import is_user_active

stripe_routes = Blueprint("stripe_routes", __name__)

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

SUPPORTED_PACKAGE_TYPES = ("monthly", "yearly")
SUPPORTED_CURRENCY = "aud"


def _get_authenticated_user():
    user = jwt_validation()
    if not user or isinstance(user, (dict, tuple)):
        return None
    return user


def _get_package_price(package, package_type):
    if package_type == "monthly":
        return package.price_per_month
    return package.price_per_year


def _validate_package_request(validated_data, user):
    package = Package.query.filter_by(
        uuid=validated_data["package"],
        is_active=True,
    ).first()
    if not package:
        return None, "Package not found or inactive."

    if user.package_id:
        return None, "User already has a package."

    package_type = validated_data["package_type"].lower()
    if package_type not in SUPPORTED_PACKAGE_TYPES:
        return None, "Invalid package type."

    currency = validated_data["currency"].lower()
    if currency != SUPPORTED_CURRENCY:
        return None, "Unsupported currency."

    try:
        amount = Decimal(str(validated_data["amount"]))
        package_price = Decimal(str(_get_package_price(package, package_type)))
    except (InvalidOperation, TypeError):
        return None, "Invalid amount."

    if amount <= 0:
        return None, "Invalid amount."
    if amount.quantize(Decimal("0.01")) != package_price.quantize(Decimal("0.01")):
        return None, "Amount does not match package price."

    return (package, package_type, currency, amount), None


def _get_or_create_stripe_customer(user, package_uuid):
    metadata = {
        "user_id": str(user.uuid),
        "package": package_uuid,
    }
    customers = stripe.Customer.list(email=user.email)

    if customers.data:
        customer_id = customers.data[0].id
        stripe.Customer.modify(customer_id, email=user.email, metadata=metadata)
        return customer_id

    customer = stripe.Customer.create(email=user.email, metadata=metadata)
    return customer.id


def _encrypt_payment_payload(payload):
    secret_key = os.getenv("JWT_KEY")
    if not secret_key:
        raise RuntimeError("JWT_KEY is not configured.")

    encryption_key = hashlib.sha256(secret_key.encode()).digest()
    payload_bytes = json.dumps(payload).encode("utf-8")
    encrypted_token = jwe.encrypt(payload_bytes, encryption_key, encryption="A256GCM")
    return base64.urlsafe_b64encode(encrypted_token).decode("utf-8")


@stripe_routes.route("/create-payment/", methods=["POST"])
@is_user_active
def create_payment_intent():
    """Create an encrypted Stripe payment setup for an active user."""
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"error": "Request body must be JSON."}), 400

        validated_data = PaymentSchema().load(data)
        user = _get_authenticated_user()
        if not user:
            return jsonify({"error": "Invalid authenticated user."}), 401

        payment_details, error = _validate_package_request(validated_data, user)
        if error:
            return jsonify({"error": error}), 400

        _, package_type, currency, amount = payment_details
        customer_id = _get_or_create_stripe_customer(user, validated_data["package"])
        payment_intent = stripe.PaymentIntent.create(
            amount=int(amount * 100),
            currency=currency,
            payment_method_types=["card"],
            receipt_email=user.email,
            customer=customer_id,
            metadata={"package_for": package_type},
        )
        ephemeral_key = stripe.EphemeralKey.create(
            stripe_version="2022-11-15",
            customer=customer_id,
        )
        payload = {
            "payment_intent": payment_intent.client_secret,
            "ephemeral_key": ephemeral_key.secret,
            "customer_id": customer_id,
        }
        access_payload = _encrypt_payment_payload(payload)
        return jsonify({"data": access_payload}), 200

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except stripe.error.StripeError as error:
        return jsonify({"error": "Stripe payment setup failed.", "message": str(error)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while creating payment intent."}), 400
