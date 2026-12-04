from datetime import datetime

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.blog.models import Blog
from app.blog.schema import BlogDetailSchema, BlogSchema
from app.shared import apply_order_by, db, jwt_validation, paginate_result
from app.shared.crud import delete, get_by_uuid, update
from app.user.permissions import is_user_admin

blog_routes = Blueprint("blog_routes", __name__)


@blog_routes.post("/register/")
@is_user_admin
def register_blog():
    """Register a new blog post."""
    try:
        blog_data = request.json
        required_fields = ["title", "text"]
        if not all(field in blog_data for field in required_fields):
            return jsonify({"error": "Missing required fields."}), 400

        current_user = jwt_validation()
        if not current_user:
            return jsonify({"error": "Unauthorized"}), 401

        blog_data.update(
            {
                "user_id": current_user.id,
                "created_by": current_user.id,
                "updated_by": current_user.id,
                "created_at": datetime.now(),
                "updated_at": datetime.now(),
                "is_active": True,
            }
        )

        # Process and validate tags
        if "blog_tag" in blog_data:
            try:
                tags = blog_data["blog_tag"]
                if isinstance(tags, str):
                    # If tags come as comma-separated string
                    tags_list = [tag.strip().lower() for tag in tags.split(",")]
                elif isinstance(tags, list):
                    # If tags come as list
                    tags_list = [tag.strip().lower() for tag in tags]
                else:
                    return jsonify({"error": "Invalid blog_tag format"}), 400

                blog_data["blog_tag"] = ",".join(tags_list)
            except Exception as e:
                return jsonify({"error": f"Invalid blog_tag format: {e!s}"}), 400

        schema = BlogSchema()
        blog = Blog(**blog_data)
        db.session.add(blog)
        db.session.flush()

        # if "images" in request.files or "thumbnail" in request.files:
        #     image_result = upload_blog_images(request, blog)
        #     if isinstance(image_result, dict) and "error" in image_result:
        #         db.session.rollback()
        #         return jsonify(image_result), 400

        db.session.commit()

        return jsonify({"details": schema.dump(blog)}), 201

    except ValidationError as ve:
        db.session.rollback()
        return jsonify({"error": "Validation error", "details": str(ve)}), 400
    except Exception:
        db.session.rollback()
        return jsonify({"error": "An unexpected error occurred."}), 400


@blog_routes.get("/<string:uuid>/")
def get_blog(uuid):
    blog = get_by_uuid(uuid, Blog)
    if not blog:
        return jsonify({"error": "blog record not found."}), 400
    schema = BlogDetailSchema()
    return jsonify({"details": schema.dump(blog)}), 200


@blog_routes.patch("/update/<string:uuid>/")
@is_user_admin
def update_blog(uuid):
    blog = get_by_uuid(uuid, Blog)
    if not blog:
        return jsonify({"error": "Blog record not found."}), 400

    data = request.get_json()
    try:
        schema = BlogSchema()
        blog_data = schema.load(data, partial=True)
        updated_blog = update(blog, blog_data)
        return jsonify({"details": schema.dump(updated_blog)}), 200

    except ValidationError:
        return (
            jsonify({"error": "An error occurred while validating blog record."}),
            400,
        )
    except Exception:
        return jsonify({"error": "An error occurred while updating blog record."}), 400


@blog_routes.delete("/delete/<string:uuid>/")
@is_user_admin
def delete_blog(uuid):
    try:
        blog = get_by_uuid(uuid, Blog)
        if not blog:
            return jsonify({"error": "Blog record not found."}), 400

        delete(blog)
        return jsonify({"message": "Blog record deleted successfully."}), 204

    except Exception:
        return (
            jsonify({"error": f"An error occurred while deleting blog {uuid} record."}),
            400,
        )


@blog_routes.get("/")
def list_blogs():
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        query = Blog.query.order_by(Blog.created_at.desc()).filter(
            Blog.is_legal.is_(False)
        )

        if search:
            query = query.filter(
                db.or_(
                    Blog.title.ilike(f"%{search}%"), Blog.blog_tag.ilike(f"%{search}%")
                )
            )

        valid_fields = ["created_at", "title"]
        query = apply_order_by(query, order_by, Blog, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        blogs = query.all()

        schema = BlogDetailSchema(many=True)
        result = schema.dump(blogs)

        paginated_result = paginate_result(result, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return jsonify({"error": "Error searching blogs", "message": str(e)}), 400
