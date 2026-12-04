from flask import Blueprint, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from app.blog.models import Blog, BlogImage
from app.blog.schema import blog_image_schema, blog_images_schema
from app.shared import db, upload_to_spaces
from app.shared.utils import DigitalOceanSpacesService
from app.user.permissions import is_user_active

blog_image_routes = Blueprint("blog_image_routes", __name__)
spaces_service = DigitalOceanSpacesService()


@blog_image_routes.route("/upload/<string:blog_uuid>/", methods=["POST"])
@is_user_active
def upload_blog_images(blog_uuid):
    """Upload multiple images for a blog"""

    blog = Blog.query.filter_by(uuid=blog_uuid).first()
    if not blog:
        return jsonify({"error": "Blog record not found."}), 400

    if "images" not in request.files:
        return jsonify({"error": "No images provided."}), 400

    images = request.files.getlist("images")
    if not images or images[0].filename == "":
        return jsonify({"error": "No images selected."}), 400

    uploaded_images = []

    for image in images:
        # Validate image size and type
        allowed_types = ["image/jpeg", "image/png", "image/jpg", "image/gif"]
        content_type = image.content_type
        if content_type not in allowed_types:
            return (
                jsonify(
                    {
                        "error": (
                            f"Image '{image.filename}' has invalid type. "
                            f"Allowed: {', '.join(allowed_types)}"
                        )
                    }
                ),
                400,
            )

        # Upload image to spaces service
        upload_result, upload_error = upload_to_spaces(
            image.read(), image.filename, image.content_type
        )
        if upload_error:
            return jsonify({"error": f"Error uploading images for blog {blog.id}"}), 400

        # Create the image record in the database
        new_image = BlogImage(
            filename=upload_result["filename"],
            original_filename=upload_result["original_filename"],
            url=upload_result["url"],
            size=upload_result["size"],
            content_type=upload_result["content_type"],
            blog_id=blog.id,
            is_primary=not blog.images,  # If no images exist, set this as primary
        )
        db.session.add(new_image)
        uploaded_images.append(new_image)

    if uploaded_images:
        try:
            db.session.commit()
            return (
                jsonify(
                    {
                        "message": (
                            f"Successfully uploaded {len(uploaded_images)} images."
                        ),
                        "images": blog_images_schema.dump(uploaded_images),
                    }
                ),
                201,
            )

        except SQLAlchemyError as e:
            db.session.rollback()
            return jsonify({"error": f"Database error: {e!s}"}), 400

    return jsonify({"error": f"Error uploading images for blog {blog.id}"}), 400


@blog_image_routes.route("/list/<string:blog_uuid>/", methods=["GET"])
def get_blog_images(blog_uuid):
    """Get all images for a blog"""

    blog = Blog.query.filter_by(uuid=blog_uuid).first()
    if not blog:
        return jsonify({"error": "Blog record not found."}), 400

    return jsonify(blog_images_schema.dump(blog.images)), 200


@blog_image_routes.route("/delete/<string:image_uuid>/", methods=["DELETE"])
@is_user_active
def delete_blog_image(image_uuid):
    """Delete a blog image"""

    image = BlogImage.query.filter_by(uuid=image_uuid).first()
    if not image:
        return jsonify({"error": "Image not found"}), 400

    try:
        # Extract the key from the URL for DigitalOcean Spaces deletion
        url_parts = image.url.split(".digitaloceanspaces.com/")
        if len(url_parts) == 2:
            key = url_parts[1]
            delete_result = spaces_service.delete_file(key)
            if not delete_result:
                return (
                    jsonify({"error": "Error deleting file from DigitalOcean Spaces."}),
                    400,
                )

        # Delete the image from database
        db.session.delete(image)
        db.session.commit()

        # If this was primary image, set another as primary
        if image.is_primary:
            other_image = BlogImage.query.filter_by(blog_id=image.blog_id).first()
            if other_image:
                other_image.is_primary = True
                db.session.commit()

        return jsonify({"message": "Image deleted successfully"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


@blog_image_routes.route("/set-primary/<string:image_uuid>/", methods=["PATCH"])
@is_user_active
def set_primary_image(image_uuid):
    """Set an image as the primary image for a blog"""

    image = BlogImage.query.filter_by(uuid=image_uuid).first()
    if not image:
        return jsonify({"error": "Image not found for the blog."}), 400

    try:
        # Clear primary status from all other images
        BlogImage.query.filter_by(blog_id=image.blog_id, is_primary=True).update(
            {BlogImage.is_primary: False}
        )

        # Set this image as primary
        image.is_primary = True
        db.session.commit()

        return (
            jsonify(
                {
                    "message": "Primary image set successfully.",
                    "image": blog_image_schema.dump(image),
                }
            ),
            200,
        )

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400
