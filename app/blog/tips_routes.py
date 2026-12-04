from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.blog.models import Tips
from app.blog.schema import TipSchema
from app.shared import (
    apply_order_by,
    create,
    db,
    delete,
    get_by_uuid,
    jwt_validation,
    paginate_result,
    update,
)
from app.user.permissions import is_user_admin

tips_routes = Blueprint("tips_routes", __name__)


# Route to create a new tips
@tips_routes.route("/create/", methods=["POST"])
@is_user_admin
def create_tips_advice():
    try:
        user = jwt_validation()
        if not user or user.user_type != "ADMIN":
            return jsonify({"error": "User is unauthorized to create tips."}), 401

        data = request.get_json()

        schema = TipSchema()
        tips_data = schema.load(data)
        tips_data["user_id"] = user.id
        return create(tips_data, Tips, schema)

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while creating record."}), 400


# Route to get a tips by uuid
@tips_routes.route("/<string:uuid>/", methods=["GET"])
@is_user_admin
def get_tips_advice(uuid):
    tips = get_by_uuid(uuid, Tips)
    if not tips:
        return jsonify({"error": "tips record not found."}), 400
    schema = TipSchema()
    return jsonify({"details": schema.dump(tips)}), 200


# Route to update a tips by uuid
@tips_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_admin
def update_tips_advice(uuid):
    tips = get_by_uuid(uuid, Tips)
    if not tips:
        return jsonify({"error": "tips record not found."}), 400

    data = request.get_json()
    try:
        schema = TipSchema()
        tips_data = schema.load(data, partial=True)
        updated_tips = update(tips, tips_data)
        return jsonify({"details": schema.dump(updated_tips)}), 200

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while updating tips record."}), 400


# Route to delete a tips by uuid
@tips_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_admin
def delete_tips_advice(uuid):
    tips_data = get_by_uuid(uuid, Tips)
    if not tips_data:
        return jsonify({"error": "tips record not found."}), 400

    delete(tips_data)
    return jsonify({"details": "tips record deleted successfully."}), 204


# Route to list all tips
@tips_routes.get("/")
@is_user_admin
def list_tips():
    """
    Endpoint to search and retrieve tips with pagination and sorting.

    Query Parameters:
        search (str): Search string for title and description
        order_by (str): Sort by created_at (default: created_at)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)
    """
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        # Base query
        query = Tips.query

        # Apply search filter if provided
        if search:
            query = query.filter(
                db.or_(
                    Tips.title.ilike(f"%{search}%"),
                    Tips.description.ilike(f"%{search}%"),
                )
            )

        # Apply ordering
        valid_fields = ["created_at", "title"]
        query = apply_order_by(query, order_by, Tips, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        tips = query.all()

        # Format blog data
        tips_list = [
            {
                "uuid": tip.uuid,
                "title": tip.title,
                "description": tip.description,
                "is_active": tip.is_active,
                "created_at": tip.created_at,
                "tip_creator_name": (
                    f"{tip.user.first_name} {tip.user.last_name}" if tip.user else None
                ),
            }
            for tip in tips
        ]

        paginated_result = paginate_result(tips_list, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return jsonify({"error": "Error searching blogs", "message": str(e)}), 400
