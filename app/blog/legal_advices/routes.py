from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.blog.models import Blog
from app.blog.schema import LegalSchema
from app.shared import (
    apply_order_by,
    db,
    jwt_validation,
    paginate_result,
)
from app.user.permissions import is_user_active, is_user_admin

legal_advices_routes = Blueprint("legal_advices_routes", __name__)


@legal_advices_routes.route("/create/", methods=["POST"])
@is_user_admin
def create_legal_advice():
    """Create a new legal advice as a blog post"""
    try:
        user = jwt_validation()
        data = request.get_json()

        blog_schema = LegalSchema()
        blog_data = {
            "title": data.get("title"),
            "text": data.get("text"),
            "is_legal": True,
            "is_active": data.get("is_active", True),
            "user_id": user.id,
        }

        blog = Blog(**blog_data)
        db.session.add(blog)
        db.session.commit()

        return (
            jsonify(
                {
                    "details": blog_schema.dump(blog),
                    "message": "Legal advice created successfully",
                }
            ),
            201,
        )

    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return (
            jsonify(
                {"error": "An error occurred while creating record", "message": str(e)}
            ),
            400,
        )


@legal_advices_routes.get("/")
@is_user_active
def list_legal():
    """
    List all legal advice blogs with pagination and sorting.

    Query Parameters:
        search (str): Search string for title and text
        order_by (str): Sort by created_at or title (default: created_at)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)
    """
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        # Base query - filter for legal advice blogs
        query = Blog.query.filter_by(is_legal=True)

        # Apply search filter if provided
        if search:
            query = query.filter(
                db.or_(
                    Blog.title.ilike(f"%{search}%"),
                    Blog.text.ilike(f"%{search}%"),  # Changed from description to text
                )
            )

        # Apply ordering
        valid_fields = ["created_at", "title"]
        query = apply_order_by(query, order_by, Blog, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        legal_blogs = query.all()
        schema = LegalSchema(many=True)

        result = schema.dump(legal_blogs)
        paginated_result = paginate_result(result, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return (
            jsonify(
                {"error": "Error retrieving legal advice blogs", "message": str(e)}
            ),
            400,
        )


@legal_advices_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_admin
def update_legal_advice(uuid):
    """Update a specific legal advice blog by UUID"""
    try:
        legal_blog = Blog.query.filter_by(uuid=uuid, is_legal=True).first()
        if not legal_blog:
            return jsonify({"error": "Legal advice blog not found"}), 404

        data = request.get_json()
        schema = LegalSchema()
        updated_data = schema.load(data, partial=True)

        # Ensure is_legal remains True
        updated_data["is_legal"] = True

        for key, value in updated_data.items():
            setattr(legal_blog, key, value)

        db.session.commit()
        return (
            jsonify(
                {
                    "details": schema.dump(legal_blog),
                    "message": "Legal advice blog updated successfully",
                }
            ),
            200,
        )

    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return (
            jsonify({"error": "Error updating legal advice blog", "message": str(e)}),
            400,
        )


@legal_advices_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_admin
def delete_legal_advice(uuid):
    """Delete a specific legal advice blog by UUID"""
    try:
        legal_blog = Blog.query.filter_by(uuid=uuid, is_legal=True).first()
        if not legal_blog:
            return jsonify({"error": "Legal advice blog not found"}), 404

        db.session.delete(legal_blog)
        db.session.commit()
        return jsonify({"message": "Legal advice blog deleted successfully"}), 204
    except Exception as e:
        db.session.rollback()
        return (
            jsonify({"error": "Error deleting legal advice blog", "message": str(e)}),
            400,
        )
