import json, base64

from app.business_listing import BusinessListingSchema, BusinessListing, BusinessListingView, Category
from app.business_listing.constants import AGENT_STATUS
from app.business_listing.utils import calculate_deal_type, delete_business_image, get_price_range
from app.business_listing.schema import BusinessListingDetailSchema, PostAgentDetailSchema, PostAgentSchema, convert_string_to_boolean, BusinessListingUpdateSchema

from app.device.constants import TOKEN_TYPE
from app.device.models import Device
from app.fcm.send_notification import business_view_stats, create_business_listing_details, create_business_tag, delete_business_listing_details, send_web_notification, send_mobile_notification, update_business_listing_details
from app.location import Location
from app.geohash import geoproximity
from app.user.constants import USER_TYPE
from app.user.permissions import is_user_active, is_user_admin_user
from app.shared import db, get_by_uuid, update, delete, apply_order_by, jwt_validation, query_data, VARIABLES, paginate_result

from datetime import datetime, timedelta, timezone
from flask import request, Blueprint, jsonify
from marshmallow import ValidationError
from sqlalchemy import or_, func

from app.business_listing.view_counts import (
    get_daily_views_report,
    get_monthly_views_report,
    get_weekly_views_report,
)

business_listing_routes = Blueprint("business_listing", __name__)

def str_to_bool(val):
    return str(val).lower() in ["true", "1", "yes"]

# # Route to create a new business listing
@business_listing_routes.post("/register/")
@is_user_active
def create_business_listing_route():
    """
    Endpoint to create a new business listing record.
    This endpoint is available to all registered users.
    """
    try:
        from app.user.models import User
        data = request.get_json()
        
        # Validate required fields
        required_fields = ["name", "price"]
        if not all(field in data for field in required_fields):
            return jsonify({"error": "Missing required fields."}), 400

        # Validate JWT token and get user information
        user = jwt_validation()

        # Check user's posting count for the current week
        start_of_week = datetime.now(timezone.utc) - timedelta(days=datetime.now().weekday())
        weekly_posts = BusinessListing.query.filter(
            BusinessListing.user_id == user.id,
            BusinessListing.created_at >= start_of_week
        ).count()

        # Convert location_uuid to location_id if provided
        location_uuid = data.get("location_uuid")
        if location_uuid:
            location = Location.query.filter_by(uuid=location_uuid).first()
            if not location:
                return jsonify({"error": "Invalid location UUID provided."}), 400
            data["location_id"] = location.id
            del data["location_uuid"]

        # Convert category_uuid to category_id if provided
        category_uuid = data.get("category_uuid")
        if category_uuid:
            category = Category.query.filter_by(uuid=category_uuid).first()
            if not category:
                return jsonify({"error": "Invalid category UUID provided."}), 400
            data["category_id"] = category.id
            del data["category_uuid"]

        # Convert agent_uuid to agent_assigned_id if provided
        agent_uuid = data.get("agent_uuid")
        if agent_uuid:
            agent = User.query.filter_by(uuid=agent_uuid).first()
            if not agent:
                return jsonify({"error": "Invalid agent UUID provided."}), 400
            data["agent_assigned_id"] = agent.id
            del data["agent_uuid"]

        # Update request data with user information
        data.update({
            "user_id": user.id,
            "created_by": user.id,
            "updated_by": user.id
        })

        # Process and validate tags
        if "tags" in data:
            try:
                # Check if the tags are in a comma-separated string format
                if isinstance(data["tags"], str):
                    tags_list = [tag.strip().lower() for tag in data["tags"].split(",")]
                else:
                    tags_list = data["tags"]
                
                # Convert to list of dictionaries
                data["tags"] = [{"tag_name": tag} for tag in tags_list]
            except Exception:
                return jsonify({"error": "Invalid tags format"}), 400
            
        # Prepare data for Firestore before schema load to avoid validation issues if fields not in schema
        firestore_details_payload = {}

        # Financial Facts
        if "cash_flow" in data: firestore_details_payload["ff_cash_flow"] = data["cash_flow"]
        if "gross_revenue" in data: firestore_details_payload["ff_gross_revenue"] = data["gross_revenue"]
        if "financial_inventory_status" in data: firestore_details_payload["ff_inventory"] = data["financial_inventory_status"]
        if "ebitda" in data: firestore_details_payload["ff_ebitda"] = data["ebitda"]
        if "established_date_str" in data: firestore_details_payload["ff_established"] = data["established_date_str"]
        if "financial_ffe_status" in data: firestore_details_payload["ff_ffe"] = data["financial_ffe_status"]

        # Detailed Information
        if "detailed_location_str" in data: firestore_details_payload["di_location"] = data["detailed_location_str"]
        if "detailed_inventory_info" in data: firestore_details_payload["di_inventory"] = data["detailed_inventory_info"]
        if "real_estate_type" in data: firestore_details_payload["di_real_estate_type"] = data["real_estate_type"]
        if "building_square_feet" in data: firestore_details_payload["di_building_square_feet"] = data["building_square_feet"]
        if "lease_expiration_date_str" in data: firestore_details_payload["di_lease_expiration"] = data["lease_expiration_date_str"]

        # Remove these keys from `data` so they don't interfere with SQL model validation,
        # unless they are already handled by a general text field like `financial_facts` or `detailed_information`
        # (Assuming your BusinessListingSchema doesn't expect these granular fields)
        keys_to_remove_from_sql_data = [
            "cash_flow", "gross_revenue", "financial_inventory_status", "ebitda",
            "established_date_str", "financial_ffe_status", "detailed_location_str",
            "detailed_inventory_info", "real_estate_type", "building_square_feet",
            "lease_expiration_date_str", "number_of_employees", "detailed_ffe_info",
            "facilities_description", "competition_analysis", "growth_expansion",
            "support_training", "reason_for_selling", "franchise"
        ]
        for key in keys_to_remove_from_sql_data:
            data.pop(key, None) # Use pop with None to avoid KeyError if not present


        # Create business listing in SQL database


        # Create business listing
        with db.session.no_autoflush:
            schema = BusinessListingSchema()
            business_listing = schema.load(data)
            db.session.add(business_listing)
            # Commit the transaction and return the created business listing
            db.session.commit()
            
            response = schema.dump(business_listing)
            response["user_uuid"] = user.uuid
            response["category_uuid"] = category_uuid
            response["agent_uuid"] = agent_uuid

            if tags_list and business_listing.uuid:
                try:
                    for tag in tags_list:
                        firebase_tag_data = {
                            "tag_name": tag,
                            "business_uuid": str(business_listing.uuid)
                        }
                        # Call the Firebase tag creation function
                        tag_response, tag_status = create_business_tag(firebase_tag_data)
                        
                        # Log if there's an issue with Firebase tag creation
                        if tag_status not in [200, 201]:
                            print(f"Warning: Failed to create Firebase tag '{tag}' for business {business_listing.uuid}")
                            
                except Exception as firebase_error:
                    print(f"Error creating Firebase tags: {firebase_error}")

            # Create Firestore document for detailed information
            if firestore_details_payload and business_listing.uuid:
                try:
                    firestore_response, firestore_status = create_business_listing_details(
                        str(business_listing.uuid),
                        firestore_details_payload
                    )
                    if firestore_status not in [200, 201]:
                        print(f"Warning: Failed to create Firestore details for business {business_listing.uuid} - {firestore_response.get('error')}")
                except Exception as firestore_error:
                    print(f"Error creating Firestore business details: {firestore_error}")

            try:
                if business_listing.want_to_buy == True:
                    fields_to_pop = [
                        'is_active', 'is_approved', 'is_expired', 'is_negotiable', 
                        'is_pending', 'is_rejected', 'is_sold', 'is_urgent', 'is_verified'
                    ]
                    for field in fields_to_pop:
                        if field in response:
                            response.pop(field)
                            
                    fcm_tokens = []
                    mobile_device_ids = []
                    
                    web_tokens = Device.query.filter_by(token_type=TOKEN_TYPE[0]).all()
                    mobile_tokens = Device.query.filter_by(token_type=TOKEN_TYPE[1]).all()

                    for device in web_tokens:
                        reciever = User.query.filter_by(uuid=device.user_uuid).first()
                        if reciever.user_type == USER_TYPE[2]:
                            fcm_tokens.append(device.fcm_token)

                    send_web_notification(
                        notification_title=f"New Want to Buy Business Listing from user {user.first_name} {user.last_name}",
                        notification_body=response,
                        fcm_tokens=fcm_tokens
                    )

                    for device in mobile_tokens:
                        reciever = User.query.filter_by(uuid=device.user_uuid).first()
                        if reciever.user_type == USER_TYPE[2]:
                            mobile_device_ids.append(device.fcm_token)
                            
                    # Convert datetime objects to ISO 8601 string format
                    response["created_at"] = response["created_at"].isoformat()
                    response["updated_at"] = response["updated_at"].isoformat()

                    mobile_response = response
                    mobile_response["notification_type"] = "MOBILE"
                    
                    # Serialize the dictionary to JSON
                    json_str = json.dumps(mobile_response)
                   
                    # Convert JSON string to bytes and base64 encode
                    json_bytes = json_str.encode("utf-8")
                    encoded_data = base64.b64encode(json_bytes)
                    encoded_str = encoded_data.decode("utf-8")
       
                    send_mobile_notification(
                        notification_title=f"New Want to Buy Business Listing from user {user.first_name} {user.last_name}",
                        notification_body=encoded_str,
                        device_ids=mobile_device_ids
                    )
                    
            except Exception as e:
                print(f"Error in want_to_buy notification logic: {e}")
                pass
    
            return jsonify({"details": response}), 201

    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error creating business record."}), 400
    
    
# # Route to get a business listing by uuid
@business_listing_routes.get("/<string:uuid>/")
def get_business_listing_route(uuid):
    try:      
        business_listing = get_by_uuid(uuid, BusinessListing)
        user = None

        if str_to_bool(request.args.get("user", "false")):
            user = jwt_validation()

        if not business_listing:
            return jsonify({"details": "Business listing record not found"}), 400

        # Add user to viewed_by_users only if they haven't viewed it yet
        if user and (not business_listing.viewed_by_users or user not in set(business_listing.viewed_by_users)):
            business_listing.viewed_by_users.append(user)
            db.session.commit()   
            
            fs_data = {
                "user_id": user.uuid, 
                "business_listing_id": business_listing.uuid
            }
            business_view_stats(fs_data)

        schema = BusinessListingDetailSchema()
        data = schema.dump(business_listing)
        count = db.session.query(
            func.count(BusinessListingView.user_id.distinct())
        ).filter(BusinessListingView.business_listing_id == business_listing.id).scalar()
        
        data["view_counts"] = count
        return jsonify({"details": data}), 200
    
    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:  
        return jsonify({"error": "Error listing data."}), 400


# # Route to update a business listing by uuid
@business_listing_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_active
def update_business_listing_route(uuid):
    try:
        business_listing = BusinessListing.query.filter_by(uuid=uuid).first()
        user = jwt_validation()
        if user.id not in [business_listing.user_id, business_listing.agent_assigned_id]:
            return jsonify({"error": "User is unauthorized to update this business listing record."}), 401
        
        data = request.get_json()  

         # Prepare data for Firestore update
        firestore_update_payload = {}

        # Financial Facts
        if "cash_flow" in data: firestore_update_payload["ff_cash_flow"] = data["cash_flow"]
        if "gross_revenue" in data: firestore_update_payload["ff_gross_revenue"] = data["gross_revenue"]
        if "financial_inventory_status" in data: firestore_update_payload["ff_inventory"] = data["financial_inventory_status"]
        if "ebitda" in data: firestore_update_payload["ff_ebitda"] = data["ebitda"]
        if "established_date_str" in data: firestore_update_payload["ff_established"] = data["established_date_str"]
        if "financial_ffe_status" in data: firestore_update_payload["ff_ffe"] = data["financial_ffe_status"]

        # Detailed Information
        if "detailed_location_str" in data: firestore_update_payload["di_location"] = data["detailed_location_str"]
        if "detailed_inventory_info" in data: firestore_update_payload["di_inventory"] = data["detailed_inventory_info"]
        if "real_estate_type" in data: firestore_update_payload["di_real_estate_type"] = data["real_estate_type"]
        if "building_square_feet" in data: firestore_update_payload["di_building_square_feet"] = data["building_square_feet"]
        if "lease_expiration_date_str" in data: firestore_update_payload["di_lease_expiration"] = data["lease_expiration_date_str"]
        if "number_of_employees" in data: firestore_update_payload["di_number_of_employees"] = data["number_of_employees"]
        if "detailed_ffe_info" in data: firestore_update_payload["di_ffe_info"] = data["detailed_ffe_info"]
        if "facilities_description" in data: firestore_update_payload["di_facilities_description"] = data["facilities_description"]
        if "competition_analysis" in data: firestore_update_payload["di_competition_analysis"] = data["competition_analysis"]
        if "growth_expansion" in data: firestore_update_payload["di_growth_expansion"] = data["growth_expansion"]
        if "support_training" in data: firestore_update_payload["di_support_training"] = data["support_training"]
        if "reason_for_selling" in data: firestore_update_payload["di_reason_for_selling"] = data["reason_for_selling"]
        if "franchise" in data: firestore_update_payload["di_franchise"] = data["franchise"]

        # Remove these keys from `data` so they don't interfere with SQL model validation
        keys_to_remove_from_sql_data = [
            "cash_flow", "gross_revenue", "financial_inventory_status", "ebitda",
            "established_date_str", "financial_ffe_status", "detailed_location_str",
            "detailed_inventory_info", "real_estate_type", "building_square_feet",
            "lease_expiration_date_str", "number_of_employees", "detailed_ffe_info",
            "facilities_description", "competition_analysis", "growth_expansion",
            "support_training", "reason_for_selling", "franchise"
        ]
        for key in keys_to_remove_from_sql_data:
            data.pop(key, None) # Use pop with None to avoid KeyError if not present


        schema = BusinessListingUpdateSchema()
        validated_data = schema.load(data, partial=True)
        model_data = update(business_listing, validated_data)
        # Update Firestore document for detailed information if payload is not empty
        if firestore_update_payload and business_listing.uuid:
            try:
                firestore_response, firestore_status = update_business_listing_details(
                    str(business_listing.uuid),
                    firestore_update_payload
                )
                if firestore_status not in [200, 201]:
                    print(f"Warning: Failed to update Firestore details for business {business_listing.uuid} - {firestore_response.get('error')}")
            except Exception as firestore_error:
                print(f"Error updating Firestore business details: {firestore_error}")

        return jsonify({"details": schema.dump(model_data)}), 200

        # return jsonify({"details": schema.dump(model_data)}), 200

    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        import traceback
        traceback.print_exc()
        db.session.rollback()
        return jsonify({"error": f"Error updating business listing {uuid}."}), 400


# # Route to delete a business listing by uuid
@business_listing_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_active
def delete_business_listing_route(uuid):
    from app.business_listing.models import BusinessImage
    try:
        business_listing = get_by_uuid(uuid, BusinessListing)
        user = jwt_validation()
        if user.user_type.upper() != USER_TYPE[2] and user.id not in [business_listing.user_id, business_listing.agent_assigned_id]:
            return jsonify({"error": "User is unauthorized to delete this business listing record."}), 401

        if not business_listing:
            return jsonify({"error": f"Business listing record {uuid} not found."}), 400
        
        image_uuids = [str(uuid[0]) for uuid in db.session.query(BusinessImage.uuid).filter_by(business_listing_id=str(business_listing.id)).all()]
        for uuid in image_uuids:
            delete_business_image(uuid)
        
        delete(business_listing)
        # Delete Firestore document for detailed information
        if business_listing.uuid:
            try:
                firestore_response, firestore_status = delete_business_listing_details(
                    str(business_listing.uuid)
                )
                if firestore_status != 200:
                    print(f"Warning: Failed to delete Firestore details for business {business_listing.uuid} - {firestore_response.get('error')}")
            except Exception as firestore_error:
                print(f"Error deleting Firestore business details: {firestore_error}")

        return jsonify({"details": "Business listing record deleted successfully."}), 204
    
    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error while removing business listing record(s)."}), 400
    

# # Route to get nearby business_listings
@business_listing_routes.route("/nearby/", methods=["GET"])
def get_nearby_business_listings():
    try:
        lat = float(request.args.get("lat"))
        lon = float(request.args.get("lon"))
        radius_km = float(request.args.get("radius", VARIABLES["DEFAULT_RADIUS"]))
        precision = int(request.args.get("precision", VARIABLES["DEFAULT_PRECISION"]))  
        schema = BusinessListingSchema()
        nearby_geohashes = geoproximity(lat, lon, radius_km, precision)
        nearby_businesses = BusinessListing.query.join(Location).filter(Location.geohash.in_(nearby_geohashes)).all()
        return jsonify({"details": schema.dump(nearby_businesses)})
    
    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid input. Please provide valid latitude, longitude, and radius."}), 400
    except Exception as e:
        return jsonify({"error": "Error while fetching business listing record(s)."}), 400
    

# # Route to filter business listings
@business_listing_routes.get("/")
def filter_business_listings():
    """
    Handles filtering, searching, ordering, and pagination of business listings.
    Example: /business-listing/?page=2&per_page=5&search=user&name=John&order_by=age:asc
    """
    try:
        schema_instance = BusinessListingSchema
        params = request.args.to_dict() if request.method == "GET" else request.json
        
        # Extract pagination and ordering parameters
        page = int(params.pop(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"]))
        per_page = int(params.pop(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"]))
        order_by = params.pop(VARIABLES["ORDER_BY"], None)
        search_query = params.pop(VARIABLES["SEARCH_BY"], None)

        # Extract filters
        category_param = params.pop("category", None)
        min_price = params.pop("min_price", None)
        max_price = params.pop("max_price", None)
        longitude = params.pop("longitude", None)
        latitude = params.pop("latitude", None)
        radius = params.pop("radius", None)
        location = params.pop("location", None)
        location_filters = { 
            Location.postal_code: params.pop("postal_code", None),
            Location.city: params.pop("city", None),
            Location.state: params.pop("state", None),
            Location.country: params.pop("country", None),
        }

        # Query initial dataset
        result = query_data(BusinessListing, schema_instance, page, per_page, order_by, search_query, 
                            extra_query=True, parameters=params)

        if isinstance(result, (dict, tuple)) and ("error" in result or ("error" in result[0] if isinstance(result, tuple) else False)):
            return paginate_result([], page, per_page)
   
        auth_header = request.headers.get("Authorization")
        user = None
        print(user)
        if auth_header:
            user = jwt_validation()
        
        buy_status = str_to_bool(params.pop("want_to_buy", "false"))
        result = result.filter(BusinessListing.want_to_buy == buy_status)
        
        if not user or (user and user.user_type.upper() != USER_TYPE[2]):
            result = result.filter(BusinessListing.is_rejected == str_to_bool("false"),
                    BusinessListing.is_approved == str_to_bool("true"),
                    BusinessListing.is_expired == str_to_bool("false"))
        
        if not buy_status:
            # # Join required tables
            result = result.join(Location, Location.id == BusinessListing.location_id).join(Category, Category.id == BusinessListing.category_id)

            # Apply category filters
            if category_param:
                category_list = [cat.strip() for cat in category_param.split(",")]
                result = result.filter(
                    or_(
                        *[Category.name.ilike(f"%{cat}%") for cat in category_list],
                        Category.parent.has(or_(*[Category.name.ilike(f"%{cat}%") for cat in category_list]))
                    )
                ).distinct()

        # Apply location filters
        for column, value in location_filters.items():
            if value:
                result = result.filter(column.ilike(f"%{value}%"))

        # Apply geolocation filter
        if longitude and latitude and radius:
            lat, long = float(latitude), float(longitude)
            radius_km = min(float(radius), VARIABLES["MAX_RADIUS"])
            nearby_geohashes = geoproximity(lat, long, radius_km, VARIABLES["DEFAULT_PRECISION"])
            if nearby_geohashes:
                result = result.filter(Location.geohash.in_(nearby_geohashes))

        # Apply price filters
        if min_price:
            result = result.filter(BusinessListing.price >= float(min_price))
        if max_price:
            result = result.filter(BusinessListing.price <= float(max_price))

        # Apply search query
        if search_query:
            result = result.filter(
                or_(
                    BusinessListing.name.ilike(f"%{search_query}%"),
                    Category.name.ilike(f"%{search_query}%"),  
                    Location.city.ilike(f"%{search_query}%"),  
                    Location.state.ilike(f"%{search_query}%"), 
                    Location.country.ilike(f"%{search_query}%")  
                )
            )
            
        # Apply location filters
        if location:
            result = result.filter(
                or_(
                    Location.postal_code.ilike(f"%{location}%"),
                    Location.city.ilike(f"%{location}%"),
                    Location.state.ilike(f"%{location}%"),
                    Location.country.ilike(f"%{location}%")
                )
            )

        # Apply sorting
        if order_by in ["created_by", "name"]:
            result = apply_order_by(result, order_by, BusinessListing, [order_by])

        # Calculate deal types
        low_price, high_price = get_price_range(db.session)

        # Fetch results and return paginated response
        obj_list = result.all()
        schema = schema_instance(many=True)
        serialized_data = schema.dump(obj_list)

         # Add deal types to results
        for item in serialized_data:
            item['deal_type'] = calculate_deal_type(
                item.get('price', 0),
                low_price,
                high_price
            )
        return jsonify(paginate_result(serialized_data, page, per_page)), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": "Error while fetching business listing record(s)."}), 400


# # Route to get total business listing count statistics
@business_listing_routes.get('/total-count/')
def total_business_listings():
    from app.user import User
    try:
        total_business_count = db.session.query(func.count(BusinessListing.id)).scalar()
        total_user_count = db.session.query(func.count()).filter(User.user_verified == True).scalar()
        total_pro_user_count = db.session.query(func.count()).filter(User.is_member == True).scalar()
        total_location_count = db.session.query(func.count(Location.id)).scalar()
        return jsonify({
            "details": [
                {"title": "Published Listings", "count": total_business_count},
                {"title": "Verified User", "count": total_user_count},
                {"title": "Pro User", "count": total_pro_user_count},
                {"title": "City Locations", "count": total_location_count}
            ]
        }), 200
    
    except Exception as e:
        return jsonify({"error": "Error counting", "message": str(e)}), 400
    
    
# # Route to get all business listing records of a user <seller, agent>
@business_listing_routes.get('/user/details/')
@is_user_active
def user_business_listing():
    user = jwt_validation()
    if not user:
        return jsonify({"error": "User is unauthorized to list business listings."}), 401
    
    try:
        params = request.args.to_dict() if request.method == "GET" else request.json
        page = int(params.pop(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"]))
        per_page = int(params.pop(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"]))

        business_listings = BusinessListing.query.filter(
            BusinessListing.user_id == user.id,
            BusinessListing.want_to_buy == False
            ).order_by(BusinessListing.created_at.desc()).all()
        
        if not business_listings:
            return jsonify(paginate_result([], page, per_page)), 200
    
        schema = BusinessListingSchema(many=True)
        result = schema.dump(business_listings)
        paginated_result = paginate_result(result, page, per_page)
        return jsonify(paginated_result), 200
    
    except Exception as e:
        return jsonify({"error": "Error retrieving business listings.", "message": str(e)}), 400
    
    
# # Route to get business listings of an agent
@business_listing_routes.get('/agent/<string:uuid>/')
def agent_business_listing(uuid):
    from app.user.models import User
    try:
        params = request.args.to_dict() if request.method == "GET" else request.json
        page = int(params.pop(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"]))
        per_page = int(params.pop(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"]))

        business_listings = (
            db.session.query(BusinessListing)
            .join(User, BusinessListing.agent_assigned_id == User.id)
            .filter(User.uuid == uuid)
            .order_by(BusinessListing.created_at.desc())
            .all()
        )
        
        if not business_listings:
            return jsonify(paginate_result([], page, per_page)), 200
    
        schema = BusinessListingSchema(many=True)
        result = schema.dump(business_listings)
        paginated_result = paginate_result(result, page, per_page)
        return jsonify(paginated_result), 200
    
    except Exception as e:
        return jsonify({"error": "Error retrieving business listings.", "message": str(e)}), 400
    

# # Route to get business listings to be reviewed by Admin
@business_listing_routes.get('admin/review/')
def review_business_listing():
    user = jwt_validation()
    if not user or user.user_type != USER_TYPE[2]:
        return jsonify({"error": "User is unauthorized to list business listings."}), 401
    
    try:
        business_listings = BusinessListing.query.filter(BusinessListing.is_approved == False, BusinessListing.is_rejected == False).order_by(BusinessListing.created_at.desc()).all()
    
        schema = BusinessListingSchema(many=True)
        result = schema.dump(business_listings)
        
        params = request.args.to_dict() if request.method == "GET" else request.json
        page = int(params.pop(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"]))
        per_page = int(params.pop(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"]))
        paginated_result = paginate_result(result, page, per_page)
        return jsonify(paginated_result), 200
    
    except Exception as e:
        return jsonify({"error": "Error retrieving business listings.", "message": str(e)}), 400
    
    
# # Route count user business listing
@business_listing_routes.get('/stats/count/<string:uuid>/')
def count_business_listings_by_user(uuid):
    from app.user import User
    user =  User.query.filter_by(uuid=uuid).first()
    if not user:
        return jsonify({"error": "User is unauthorized to access this data."}), 401
    
    try:
        total_count = db.session.query(func.count(BusinessListing.id)).filter_by(user_id=user.id).scalar()
        active_business_count = db.session.query(func.count(BusinessListing.id)).filter_by(user_id=user.id, is_active=True).scalar()
        expired_business_count = db.session.query(func.count(BusinessListing.id)).filter_by(user_id=user.id, is_expired=True).scalar()
        total_wishlist_count = db.session.query(func.count(BusinessListing.id)).filter(BusinessListing.user_wishlist_id == user.id).scalar()
        return jsonify({
            "details":[
            {
                "total_posted_listings": total_count,
                "favourite_listings": total_wishlist_count,
                "active_listings": active_business_count,
                "expired_listings": expired_business_count
            }
        ]}), 200
    
    except Exception as e:
        return jsonify({"error": "Error counting business listings."}), 400
    
    
# # Route count user business listing for admin
@business_listing_routes.get("admin/stats/count/<string:uuid>/")
def count_business_listings_by_admin(uuid):
    from app.user import User
    user =  User.query.filter_by(uuid=uuid).first()
    if not user or user.user_type != USER_TYPE[2]:
        return jsonify({"error": "User is unauthorized to access this data."}), 401
    
    try:
        total_count = db.session.query(func.count(BusinessListing.id)).filter_by(user_id=user.id).scalar()
        approved_business_count = db.session.query(func.count(BusinessListing.id)).filter_by(is_approved=True).scalar()
        under_review_count = db.session.query(func.count(BusinessListing.id)).filter_by(is_approved=False).scalar()
        return jsonify({
            "details":[
            {
                "total_posted_listings": total_count,
                "approved_listings": approved_business_count,
                "under_review_listing": under_review_count
            }
        ]}), 200
    
    except Exception as e:
        return jsonify({"error": "Error counting business listings."}), 400
    
    
# # Route to count views of business listing 
@business_listing_routes.get("/view-count/<string:uuid>/")
def view_business_listing(uuid):
    business_listing = BusinessListing.query.filter_by(uuid=uuid).first()
    from app.shared.jwt import jwt_validation 
    user = jwt_validation()
    if not user:
        return jsonify({"details": "User not found"}), 400
    
    if not business_listing:
        return jsonify({"details": "Business listing record not found"}), 400

    if user and not business_listing.viewed_by_users or not (user in business_listing.viewed_by_users):
        business_listing.viewed_by_users.append(user)
        data = {
            "user_id": user.uuid, 
            "business_listing_id": uuid
        }
        business_view_stats(data)
        db.session.commit()
        
    count = db.session.query(func.count(BusinessListingView.user_id.distinct())) \
        .filter(BusinessListingView.business_listing_id == business_listing.id).scalar()

    return jsonify({"views_count": count}), 200


@business_listing_routes.get("/views/daily/")
@is_user_active
def daily_views():
    user = jwt_validation()
    return get_daily_views_report(user.uuid)


@business_listing_routes.get("/views/weekly/")
@is_user_active
def weekly_views():
    user = jwt_validation()
    return get_weekly_views_report(user.uuid)


@business_listing_routes.get("/views/monthly/")
@is_user_active
def monthly_views():
    user = jwt_validation()
    return get_monthly_views_report(user.uuid)


# # Route to post via agent
@business_listing_routes.post("/post_via_agent/<string:agent_uuid>/")
@is_user_admin_user
def post_via_agent(agent_uuid):
    try:
        from app.user import User
        user = jwt_validation()

        if not user:
            return jsonify({"error": "User is unauthorized to create post via agent record."}), 401
        
        # Get agent by UUID
        agent = User.query.filter_by(uuid=agent_uuid).first()
        if not agent:
            return jsonify({"error": "Agent not found."}), 404

        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided."}), 400
        
        # Add agent_assigned_id using the agent's actual ID
        data['agent_assigned_id'] = agent.id
        data['agent_status'] = AGENT_STATUS[0]  

        # Add user and system fields
        data.update({
            "user_id": user.id,
            "created_by": user.id,
            "updated_by": user.id,
        })

        schema = PostAgentSchema()
        post_data = schema.load(data)
        business_listing = BusinessListing(**post_data)
        db.session.add(business_listing)
        db.session.commit()

        return jsonify({
            "message": "Business listing created successfully via agent",
            "details": schema.dump(business_listing)
        }), 201

    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({
            "error": "An error occurred while creating record",
            "details": str(e)
        }), 400


# # Route to edit a business listing via agent
@business_listing_routes.patch("/post_via_agent/update/<string:listing_uuid>/")
def edit_agent_listing(listing_uuid):
    try:
        user = jwt_validation()
        if not user:
            return jsonify({"error": "User not found"}), 401

        # Get the listing first
        listing = BusinessListing.query.filter_by(uuid=listing_uuid).first()
        if not listing:
            return jsonify({"error": "Business listing not found"}), 404

        # Check if the current user is the assigned agent
        if listing.agent_assigned_id != user.id:
            return jsonify({"error": "Only the assigned agent can edit this listing"}), 403

        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400

        schema = PostAgentSchema()
        validated_data = schema.load(data, partial=True)
        
        # Prevent changing certain fields
        protected_fields = ['agent_assigned_id', 'user_id', 'created_by']
        for field in protected_fields:
            validated_data.pop(field, None)
            
        # Update the listing
        for key, value in validated_data.items():
            setattr(listing, key, value)
        
        listing.updated_by = user.id
        db.session.commit()

        return jsonify({
            "message": "Business listing updated successfully",
            "details": schema.dump(listing)
        }), 200

    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Server error", "details": str(e)}), 500


# Route to list all post_via_agent business
@business_listing_routes.get("/post_via_agent/")
def list_agent_assigned_listings():
    """
    Endpoint to get business listings assigned to the logged-in agent with pagination and sorting.
    
    Query Parameters:
        search (str): Search string for name and description
        order_by (str): Sort by created_at (default: created_at)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)
    """
    try:
        # Get logged in user/agent
        user = jwt_validation()
        if not user:
            return jsonify({"error": "User not authenticated"}), 401

        params = request.args.to_dict()
        page = int(params.pop('page', 1))
        per_page = int(params.pop('per_page', 10))
        order_by = params.pop('order_by', 'created_at')
        search = params.pop('search', '').strip()

        # Base query - filter by logged in agent
        query = BusinessListing.query.filter(BusinessListing.agent_assigned_id == user.id)

        # Apply search filter if provided
        if search:
            query = query.filter(
                db.or_(
                    BusinessListing.name.ilike(f"%{search}%"),
                    BusinessListing.description.ilike(f"%{search}%"),
                    BusinessListing.agent_status.ilike(f"%{search}%")
                )
            )

        # Apply ordering
        valid_fields = ['created_at', 'name']
        query = apply_order_by(query, order_by, BusinessListing, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        listings = query.all()

        schema = PostAgentDetailSchema(many=True)
        serialized_listings = schema.dump(listings)

        paginated_result = paginate_result(serialized_listings, page, per_page)
        return jsonify({"details": paginated_result}), 200
    
    except ValidationError as e:
        db.session.rollback()
        return jsonify({"error": "Validation failed", "message": str(e)}), 400
    except Exception as e:
        return jsonify({
            "error": "Error retrieving agent listings",
            "message": str(e)
        }), 400