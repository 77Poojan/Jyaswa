from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.blog.models import Blog, BlogComment
from app.blog.schema import BlogCommentDetailSchema, BlogCommentSchema
from app.shared import apply_order_by, db, jwt_validation, paginate_result
from app.shared.crud import delete, get_by_uuid, update
from app.user.permissions import is_user_active, is_user_admin

blog_comment_routes = Blueprint("blog_comment_routes", __name__)


@blog_comment_routes.post("/upload/<string:blog_uuid>/")
@is_user_active
def upload_blog_comments(blog_uuid):
    """Create a new comment for a blog."""
    try:
        user = jwt_validation()
        if not user:
            return jsonify({"error": "User is unauthorized to comment on blogs."}), 404

        blog = Blog.query.filter_by(uuid=blog_uuid).first()
        if not blog:
            return jsonify({"error": "Blog not found"}), 404

        comment_data = request.get_json()
        if not comment_data.get("comment"):
            return jsonify({"error": "Comment is required"}), 400

        # Add blog reference to comment data
        comment_data.update(
            {
                "blog_id": blog.id,
                "created_by": user.id,
                "updated_by": user.id,
                "is_active": True,
            }
        )

        schema = BlogCommentDetailSchema()
        comment = BlogComment(**comment_data)
        db.session.add(comment)
        db.session.commit()

        return jsonify({"details": schema.dump(comment)}), 201

    except ValidationError as ve:
        return jsonify({"error": str(ve)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"An error occurred: {e!s}"}), 500


@blog_comment_routes.get("/<string:uuid>/")
@is_user_active
def get_blog_comment(uuid):
    comment = get_by_uuid(uuid, BlogComment)
    if not comment:
        return jsonify({"details": []}), 200
    schema = BlogCommentDetailSchema()
    return jsonify({"details": schema.dump(comment)}), 200


@blog_comment_routes.patch("/update/<string:uuid>/")
@is_user_active
def update_comment(uuid):
    comment = get_by_uuid(uuid, BlogComment)
    if not comment:
        return jsonify({"error": "Comment record not found."}), 400

    data = request.get_json()
    try:
        schema = BlogCommentSchema()
        comment_data = schema.load(data, partial=True)
        updated_comment = update(comment, comment_data)
        return jsonify({"details": schema.dump(updated_comment)}), 200

    except ValidationError:
        return (
            jsonify({"error": "An error occurred while validating comment record."}),
            400,
        )
    except Exception:
        return (
            jsonify({"error": "An error occurred while updating comment record."}),
            400,
        )


@blog_comment_routes.delete("/delete/<string:uuid>/")
@is_user_admin
def delete_comment(uuid):
    try:
        comment = get_by_uuid(uuid, BlogComment)
        if not comment:
            return jsonify({"error": "Comment record not found."}), 400

        delete(comment)
        return jsonify({"message": "Comment deleted successfully."}), 204

    except Exception:
        return (
            jsonify(
                {"error": f"An error occurred while deleting comment {uuid} record."}
            ),
            400,
        )


@blog_comment_routes.get("/list/")
def list_all_comments():
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        query = BlogComment.query.order_by(BlogComment.created_at.desc())

        if search:
            query = query.filter(
                db.or_(
                    BlogComment.email.ilike(f"%{search}%"),
                    BlogComment.comment.ilike(f"%{search}%"),
                )
            )

        valid_fields = ["created_at", "comment"]
        query = apply_order_by(query, order_by, BlogComment, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        blogs = query.all()

        schema = BlogCommentSchema(many=True)
        result = schema.dump(blogs)

        paginated_result = paginate_result(result, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return (
            jsonify({"error": "Error searching blog comments", "message": str(e)}),
            400,
        )


@blog_comment_routes.get("/blog/<string:blog_uuid>/")
def list_blog_comments(blog_uuid):
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        query = (
            BlogComment.query.join(Blog)
            .filter(Blog.uuid == blog_uuid)
            .order_by(BlogComment.created_at.desc())
        )

        if search:
            query = query.filter(
                db.or_(
                    BlogComment.email.ilike(f"%{search}%"),
                    BlogComment.comment.ilike(f"%{search}%"),
                )
            )

        valid_fields = ["created_at", "comment"]
        query = apply_order_by(query, order_by, BlogComment, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        blogs = query.all()

        schema = BlogCommentDetailSchema(many=True)
        result = schema.dump(blogs)

        paginated_result = paginate_result(result, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return (
            jsonify({"error": "Error searching blog comments", "message": str(e)}),
            400,
        )
