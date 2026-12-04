from sqlalchemy.exc import SQLAlchemyError

from app.blog.models import BlogImage
from app.shared import db, upload_to_spaces
from app.shared.utils import DigitalOceanSpacesService

spaces_service = DigitalOceanSpacesService()


def upload_blog_images(request, blog):
    """Upload multiple images for a blog, and mark the thumbnail as primary image"""

    allowed_types = ["image/jpeg", "image/png", "image/jpg", "image/gif"]

    # Get the thumbnail and images from the request
    thumbnail = request.files.get("thumbnail")
    images = request.files.getlist("images")

    uploaded_images = []

    # Handle the thumbnail if provided
    if thumbnail:
        # Validate thumbnail
        content_type = thumbnail.content_type
        if content_type not in allowed_types:
            return {
                "error": (
                    "Thumbnail has invalid type. "
                    f"Allowed types: {', '.join(allowed_types)}"
                )
            }, 400

        # Upload the thumbnail image to storage service
        upload_result, upload_error = upload_to_spaces(
            thumbnail.read(), thumbnail.filename, content_type
        )
        if upload_error:
            return {"error": f"Error uploading thumbnail for blog {blog.uuid}."}, 400

        # Create the thumbnail image record and mark as primary
        thumbnail_image = BlogImage(
            filename=upload_result["filename"],
            original_filename=upload_result["original_filename"],
            url=upload_result["url"],
            size=upload_result["size"],
            content_type=upload_result["content_type"],
            blog_id=blog.id,
            is_primary=True,
        )
        db.session.add(thumbnail_image)
        uploaded_images.append(thumbnail_image)

    # Handle additional images if provided
    if images and images[0].filename != "":
        for image in images:
            # Validate image type
            content_type = image.content_type
            if content_type not in allowed_types:
                return {
                    "error": (
                        f"Image '{image.filename}' has invalid type. "
                        f"Allowed types: {', '.join(allowed_types)}"
                    )
                }, 400

            # Upload image
            upload_result, upload_error = upload_to_spaces(
                image.read(), image.filename, content_type
            )
            if upload_error:
                return {
                    "error": (
                        f"Error uploading image '{image.filename}' "
                        f"for blog {blog.id}."
                    )
                }, 400

            # Create image record
            new_image = BlogImage(
                filename=upload_result["filename"],
                original_filename=upload_result["original_filename"],
                url=upload_result["url"],
                size=upload_result["size"],
                content_type=upload_result["content_type"],
                blog_id=blog.id,
                is_primary=False,  # Only thumbnail is primary
            )
            db.session.add(new_image)
            uploaded_images.append(new_image)

    # Commit if images were uploaded
    if uploaded_images:
        try:
            db.session.commit()
            return 200
        except SQLAlchemyError:
            db.session.rollback()
            return {"error": f"Error saving images for blog {blog.uuid}."}, 400

    return []


def delete_blog_image(image_uuid):
    """Delete a blog image"""
    image = BlogImage.query.filter_by(uuid=image_uuid).first()
    if not image:
        return 400

    try:
        # Extract key from URL for DigitalOcean Spaces deletion
        url_parts = image.url.split(".digitaloceanspaces.com/")
        if len(url_parts) == 2:
            key = url_parts[1]
            delete_result = spaces_service.delete_file(key)
            if not delete_result:
                return 400

        return 200

    except Exception:
        return 400
