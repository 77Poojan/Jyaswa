from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.blog.models import FAQ
from app.blog.schema import FaqSchema
from app.shared import (
    create,
    delete,
    get_by_uuid,
    jwt_validation,
    update,
)
from app.user.permissions import is_user_admin

faq_routes = Blueprint("faq_routes", __name__)


# Route to create a new faq
@faq_routes.route("/create/", methods=["POST"])
@is_user_admin
def create_faq():
    try:
        user = jwt_validation()
        data = request.get_json()

        schema = FaqSchema()
        faq_data = schema.load(data)
        faq_data["user_id"] = user.id
        return create(faq_data, FAQ, schema)

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while creating record."}), 400


# Route to get a faq by uuid
@faq_routes.route("/<string:uuid>/", methods=["GET"])
def get_faq(uuid):
    faq = get_by_uuid(uuid, FAQ)
    if not faq:
        return jsonify({"error": "FAQ record not found."}), 400
    schema = FaqSchema()
    return jsonify({"details": schema.dump(faq)}), 200


# Route to update a faq by uuid
@faq_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_admin
def update_faq(uuid):
    faq = get_by_uuid(uuid, FAQ)
    if not faq:
        return jsonify({"error": "faq record not found."}), 400

    data = request.get_json()
    try:
        schema = FaqSchema()
        faq_data = schema.load(data, partial=True)
        updated_faq = update(faq, faq_data)
        return jsonify({"details": schema.dump(updated_faq)}), 200

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while updating faq record."}), 400


# Route to delete a faq by uuid
@faq_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_admin
def delete_faq(uuid):
    faq_data = get_by_uuid(uuid, FAQ)
    if not faq_data:
        return jsonify({"error": "faq record not found."}), 400

    delete(faq_data)
    return jsonify({"details": "faq record deleted successfully."}), 204
