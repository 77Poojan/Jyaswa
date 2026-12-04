from app.fcm.send_notification import (
    create_business_tag, 
    get_all_tags_with_businesses, 
    get_businesses_by_tag, 
    get_popular_tags_view, 
    remove_business_from_tag
)
from app.user.permissions import is_user_admin_user
from flask import request, Blueprint, jsonify


# # Create a Blueprint for package related routes
business_listing_tags_routes = Blueprint("business_tags", __name__)

# # Using firebase cloud messaging to get all tags with businesses
# Route to add a business to a tag (alternative to the one in business listing route)
@business_listing_tags_routes.post("/add-tag/")
@is_user_admin_user
def add_business_tag():
    """Add a business to a specific tag"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({"error": "No data provided"}), 400
            
        tag_name = data.get("tag_name")
        business_uuid = data.get("business_uuid")
        
        if not tag_name or not business_uuid:
            return jsonify({
                "error": "Missing required fields. Both tag_name and business_uuid are required."
            }), 400
            
        return create_business_tag(data)
        
    except Exception as e:
        print(f"Error in add_business_tag: {e}")
        return jsonify({"error": "Internal server error"}), 500
    

# Route to get all tags with associated businesses
@business_listing_tags_routes.get("/details/")
@is_user_admin_user
def tags_views():
    return get_all_tags_with_businesses()


# Route to get popular tags view
@business_listing_tags_routes.get("/popular/")
def popular_tags_views():
    return get_popular_tags_view()


# Route to remove a business from a tag
@business_listing_tags_routes.post("/remove-tag/")
@is_user_admin_user
def remove_tag():
    data = request.get_json()
    if not data :
        return jsonify({"error": "No data provided."}), 400
    
    tag_name = data.get("tag_name")
    business_uuid = data.get("business_uuid")

    if not tag_name or not business_uuid:
        return jsonify({"error": "Tag name and business UUID are required."}), 400
    
    return remove_business_from_tag(tag_name, business_uuid)


# Route to get all businesses that use a specific tag
@business_listing_tags_routes.get("/businesses-by-tag/<string:tag_name>/")
# @is_user_active
def get_businesses_by_tagname(tag_name):
    """Get all businesses that use a specific tag (POST version)"""
    try:
        if not tag_name:
            return jsonify({"error": "Tag name is required."}), 400 
        return get_businesses_by_tag(tag_name)
        
    except Exception as e:
        print(f"Error in get_businesses_by_tag_post: {e}")
        return jsonify({"error": "Internal server error"}), 400
