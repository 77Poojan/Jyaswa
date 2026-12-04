from flask import jsonify, request
from marshmallow import ValidationError

from app.business_listing.models import BusinessListing
from app.shared import db
from app.shared.crud import get_by_uuid, update
from app.shared.jwt import jwt_validation
from app.shared.utils import apply_order_by, paginate_result
from app.user.admin import user_admin_routes
from app.user.admin.schema import (
    ByAdminBusinessListingSchema,
    ByAdminUserDetailSchema,
    ByAdminUserListSchema,
    ByAdminUserUpdateSchema,
)
from app.user.models import User
from app.user.permissions import is_user_admin


@user_admin_routes.post("/edit/user/<string:uuid>/")
@is_user_admin
def update_user_by_admin(uuid):
    try:
        data = request.get_json(silent=True) or {}
        validated_data = ByAdminUserUpdateSchema().load(data, partial=True)
        user = User.query.filter_by(uuid=uuid).first()
        if not user:
            return jsonify({"error": f"User {uuid} not found."}), 400

        update(user, validated_data)
        return jsonify({"message": f"User {uuid} record updated successfully."}), 200
    except ValidationError as err:
        db.session.rollback()
        return jsonify({"error": str(err)}), 400
    except Exception:
        db.session.rollback()
        return (
            jsonify({"error": f"An error occurred while updating user {uuid} record."}),
            400,
        )


@user_admin_routes.post("/edit/business-listing/<string:business_uuid>/")
@is_user_admin
def update_business_listing_by_admin(business_uuid):
    try:
        business_data = request.get_json(silent=True) or {}
        admin = jwt_validation()
        business_data["updated_by"] = admin.id
        validated_data = ByAdminBusinessListingSchema().load(
            business_data, partial=True
        )

        business_listing = BusinessListing.query.filter_by(uuid=business_uuid).first()
        if not business_listing:
            return (
                jsonify({"error": f"Business listing {business_uuid} not found."}),
                400,
            )

        update(business_listing, validated_data)
        return (
            jsonify(
                {
                    "message": f"Business listing {business_uuid} record updated successfully."
                }
            ),
            200,
        )
    except ValidationError as err:
        db.session.rollback()
        return jsonify({"error": str(err)}), 400
    except Exception:
        db.session.rollback()
        return (
            jsonify(
                {
                    "error": f"An error occurred while updating business listing {business_uuid} record."
                }
            ),
            400,
        )


@user_admin_routes.get("/users/")
@is_user_admin
def list_users():
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        query = User.query
        if search:
            query = query.filter(
                db.or_(
                    User.first_name.ilike(f"%{search}%"),
                    User.middle_name.ilike(f"%{search}%"),
                    User.last_name.ilike(f"%{search}%"),
                    User.email.ilike(f"%{search}%"),
                    User.user_type.ilike(f"%{search}%"),
                )
            )

        query = apply_order_by(query, order_by, User, ["created_at", "first_name"])
        if query is None:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        users = query.all()
        serialized_users = ByAdminUserListSchema(many=True).dump(users)
        return (
            jsonify({"details": paginate_result(serialized_users, page, per_page)}),
            200,
        )
    except (TypeError, ValueError):
        return jsonify({"error": "Page and per_page must be integers."}), 400
    except Exception:
        return jsonify({"error": "Error searching users"}), 400


@user_admin_routes.get("/user/<string:uuid>/")
@is_user_admin
def get_specific_user_detail(uuid):
    try:
        user = get_by_uuid(uuid, User)
        if not user:
            return jsonify({"error": "User not found."}), 400

        return jsonify({"details": ByAdminUserDetailSchema().dump(user)}), 200
    except Exception:
        return jsonify({"error": "Error fetching user details."}), 400
