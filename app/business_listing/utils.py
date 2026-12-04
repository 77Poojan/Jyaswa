from sqlalchemy import func
from app.business_listing.models import BusinessImage, BusinessListing
from app.business_listing.schema import business_images_schema
from app.shared.utils import DigitalOceanSpacesService
from app.shared import db, upload_to_spaces
from sqlalchemy.exc import SQLAlchemyError

spaces_service = DigitalOceanSpacesService()

def upload_business_images(request, business):
    """Upload multiple images for a business listing, and mark the thumbnail as primary image"""
    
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
            return {"error": f"Thumbnail has invalid type. Allowed types: {', '.join(allowed_types)}"}, 400
        
        # Upload the thumbnail image to your storage service
        upload_result, upload_error = upload_to_spaces(thumbnail.read(), thumbnail.filename, content_type)
        if upload_error:
            return {"error": f"Error uploading thumbnail for business listing {business.uuid}."}, 400

        # Create the thumbnail image record and mark as primary
        thumbnail_image = BusinessImage(
            filename=upload_result["filename"],
            original_filename=upload_result["original_filename"],
            url=upload_result["url"],
            size=upload_result["size"],
            content_type=upload_result["content_type"],
            business_listing_id=business.id,
            is_primary=True 
        )
        db.session.add(thumbnail_image)
        uploaded_images.append(thumbnail_image)
        
     # Check if images are provided in the request
    if "images" not in request.files:
        pass
        # return {"error": "No images provided."}, 400
        
    # Check if at least one image is selected
    elif not images or images[0].filename == "":
        pass
        # return {"error": "No images selected."}, 400
    
    else:
        # Handle the uploaded images
        for image in images:
            # Validate image size and type
            content_type = image.content_type
            if content_type not in allowed_types:
                return {"error": f"Image '{image.filename}' has an invalid type. Allowed types: {', '.join(allowed_types)}"}, 400

            # Upload the image to your storage service (e.g., spaces)
            upload_result, upload_error = upload_to_spaces(image.read(), image.filename, content_type)
            if upload_error:
                return {"error": f"Error uploading image '{image.filename}' for business listing {business.id}."}, 400

            # Create a new image record in the database
            new_image = BusinessImage(
                filename=upload_result["filename"],
                original_filename=upload_result["original_filename"],
                url=upload_result["url"],
                size=upload_result["size"],
                content_type=upload_result["content_type"],
                business_listing_id=business.id,
                is_primary=False  
            )
            db.session.add(new_image)
            uploaded_images.append(new_image)

    # Commit the transaction if images are uploaded
    if uploaded_images:
        try:
            db.session.commit()
            return 200
        except SQLAlchemyError as e:
            db.session.rollback()
            return {"error": f"Error uploading images for business listing {business.uuid}."}, 400
    
    # return {"error": f"No images uploaded for business listing {business.uuid}."}, 400
    return []


def delete_business_image(image_uuid):
    """Delete a business listing image"""
    image = BusinessImage.query.filter_by(uuid=image_uuid).first()
    if not image:
        return 400
    
    try:
        # Extract the key from the URL for DigitalOcean Spaces deletion
        # URL format: https://bucket.region.digitaloceanspaces.com/folder/filename
        url_parts = image.url.split('.digitaloceanspaces.com/')
        if len(url_parts) == 2:
            key = url_parts[1]
            
            # Delete the image from DigitalOcean Spaces using the extracted key
            delete_result = spaces_service.delete_file(key)
            if not delete_result:  # If delete_file returns False, return an error
                return 400
               
        return 200
    
    except Exception as e:
        return 400
    
def calculate_deal_type(current_price, low_price, high_price):
    """
    Calculate deal type based on price percentile:
    - Below 25th percentile: BEST DEALS
    - Between 25th and 75th percentile: GOOD
    - Above 75th percentile: FAIR OFFER
    """
    try:
        if low_price >= high_price:
            return "FAIR OFFER"
            
        percentile = (current_price - low_price) / (high_price - low_price) * 100
        
        if percentile <= 25:
            return "BEST DEALS"
        elif percentile <= 75:
            return "GOOD"
        else:
            return "FAIR OFFER"
    except (TypeError, ZeroDivisionError):
        return "FAIR OFFER"


def get_price_range(session, category_id=None):
    """Get lowest and highest prices from active listings"""
    query = session.query(
        func.min(BusinessListing.price).label('min_price'),
        func.max(BusinessListing.price).label('max_price')
    ).filter(
        BusinessListing.is_active == True,
        BusinessListing.is_approved == True
    )
    
    if category_id:
        query = query.filter(BusinessListing.category_id == category_id)
        
    result = query.first()
    return result.min_price or 0, result.max_price or 0