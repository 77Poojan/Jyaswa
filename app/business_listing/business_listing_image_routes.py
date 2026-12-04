from app.business_listing import BusinessListing
from app.business_listing.models import BusinessImage
from app.business_listing.schema import business_image_schema, business_images_schema
from app.shared.utils import DigitalOceanSpacesService
from app.shared import db, upload_to_spaces
from flask import request, Blueprint, jsonify
from sqlalchemy.exc import SQLAlchemyError

business_image_routes = Blueprint("business_image_routes", __name__)
spaces_service = DigitalOceanSpacesService()

# Route to upload business listing images
@business_image_routes.route("/upload/<string:business_uuid>/", methods=["POST"])
def upload_business_images(business_uuid):
    """Upload multiple images for a business listing"""
    
    business = BusinessListing.query.filter_by(uuid=business_uuid).first()
    if not business:
        return jsonify({"error": "Business listing record not found."}), 400
    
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
            return jsonify({"error": f"Image '{image.filename}' has invalid type. Allowed: {', '.join(allowed_types)}"}), 400

        # Upload image to spaces service
        upload_result, upload_error = upload_to_spaces(image.read(), image.filename, image.content_type)
        if upload_error:
            return jsonify({"error": f"Error uploading images for business lisiting {business.id}"}), 400

        # Create the image record in the database
        new_image = BusinessImage(
            filename=upload_result["filename"],
            original_filename=upload_result["original_filename"],
            url=upload_result["url"],
            size=upload_result["size"],
            content_type=upload_result["content_type"],
            business_listing_id=business.id,
            is_primary=not business.images  # If no images exist, set this as primary
        )
        db.session.add(new_image)
        uploaded_images.append(new_image)
    
    if uploaded_images:
        try:
            db.session.commit()
            return jsonify({
                "message": f"Successfully uploaded {len(uploaded_images)} images.",
                "images": business_images_schema.dump(uploaded_images),
            }), 201
            
        except SQLAlchemyError as e:
            db.session.rollback()
            return jsonify({"error": f"Database error: {str(e)}"}), 400
        
    else:
        return jsonify({"error": f"Error uploading images for business lisiting {business.id}"}), 400
    

# # Route to business listing images
@business_image_routes.route("/list/<string:business_uuid>/", methods=["GET"])
def get_business_images(business_uuid):
    """Get all images for a business listing"""
    
    business = BusinessListing.query.filter_by(uuid=business_uuid).first()
    if not business:
        return jsonify({"error": "Business listing record not found."}), 400
    
    return jsonify(business_images_schema.dump(business.images)), 200


# # Route for deleting business listing images
@business_image_routes.route("/delete/<string:image_uuid>/", methods=["DELETE"])
def delete_business_image(image_uuid):
    """Delete a business listing image"""
    
    # Get the image record from the database
    image = BusinessImage.query.filter_by(uuid=image_uuid).first()
    if not image:
        return jsonify({"error": "Image not found"}), 400
    
    try:
        # Extract the key from the URL for DigitalOcean Spaces deletion
        # URL format: https://bucket.region.digitaloceanspaces.com/folder/filename
        url_parts = image.url.split('.digitaloceanspaces.com/')
        if len(url_parts) == 2:
            key = url_parts[1]
            
            # Delete the image from DigitalOcean Spaces using the extracted key
            delete_result = spaces_service.delete_file(key)
            if not delete_result:  # If delete_file returns False, return an error
                return jsonify({"error": f"Error deleting file from DigitalOcean Spaces."}), 400
        
        # Delete the image from the database
        db.session.delete(image)
        db.session.commit()
        
        # If this was the primary image and other images exist,
        # set another image as primary
        if image.is_primary:
            other_image = BusinessImage.query.filter_by(business_listing_id=image.business_listing_id).first()
            if other_image:
                other_image.is_primary = True
                db.session.commit()
        
        return jsonify({"message": f"Image deleted successfully for business listing image {image_uuid}"}), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# # Route to set primary business listing images
@business_image_routes.route("/set-primary/<string:image_uuid>/", methods=["PATCH"])
def set_primary_image(image_uuid):
    """Set an image as the primary image for a business listing"""

    image = BusinessImage.query.filter_by(uuid=image_uuid).first()
    if not image:
        return jsonify({"error": "Image not found for the business listing."}), 400
    
    try:
        # Clear primary status from all other images for this business
        BusinessImage.query.filter_by(
            business_listing_id=image.business_listing_id, 
            is_primary=True
        ).update({BusinessImage.is_primary: False})
        
        # Set this image as primary
        image.is_primary = True
        db.session.commit()
        
        return jsonify({
            "message": "Primary image set successfully.",
            "image": business_image_schema.dump(image)
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400


# # Route to upload business listing images
@business_image_routes.route("/uploads/", methods=["POST"])
def upload_file():
    # Check if the 'file' key exists in the form data
    if "image" not in request.files:
        return jsonify({"error": "No image part"}), 400
    
    file = request.files["image"]
    
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400
    
    try:
        filename = file.filename
        return jsonify({"message": f"File '{filename}' uploaded successfully!"}), 200
    
    except Exception as e:
        return jsonify({"error": f"Error while uploading file: {str(e)}"}), 500