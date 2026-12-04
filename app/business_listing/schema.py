from marshmallow import fields, Schema, pre_load, post_load, post_dump, validates, ValidationError
from app.location.models import Location
from app.location.schema import LocationSchema
from app.shared.database import db
from app.business_listing.models import BusinessListing, BusinessImage, BusinessTags, Category
from app.business_listing.constants import AGENT_STATUS, DEALS
from sqlalchemy.orm import aliased
from app.fcm.send_notification import get_business_listing_details


def convert_string_to_boolean(data):
    boolean_fields = [
        'is_active', 'is_verified', 'is_negotiable', 
        'is_urgent', 'is_expired', 'for_rent', 'is_pending', 
        'is_sold', 'is_rejected', 'by_buyer'
    ]
    for field in boolean_fields:
        if field in data:
            if isinstance(data[field], str):
                if data[field].lower() == 'true':
                    data[field] = True
                elif data[field].lower() == 'false':
                    data[field] = False
    return data


class BusinessTagSchema(Schema):
    class Meta:
        model = BusinessTags
        fields = ("uuid", "tag_name", "created_at", "updated_at")
    
    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    tag_name = fields.String(required=False)


class BusinessSpecificImageSchema(Schema):
    class Meta:
        model = BusinessImage
        load_instance = False
        sqla_session = db.session
        fields = ("url", "is_primary", "uuid")


class BusinessImageSchema(Schema):
    class Meta:
        model = BusinessImage
        load_instance = False
        sqla_session = db.session
        fields = ("id", "uuid", "filename", "original_filename", "url", "size", 
                  "content_type", "is_primary", "created_at", "updated_at", "business_listing_id")
    
    # Mark fields as read-only (dump-only)
    id = fields.Integer(dump_only=True)
    uuid = fields.String(dump_only=True)
    filename = fields.String(dump_only=True)
    url = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    
    # Fields that can be loaded
    original_filename = fields.String(required=True)
    size = fields.Integer(required=True)
    content_type = fields.String(required=True)
    is_primary = fields.Boolean(default=False)
    business_listing_id = fields.Integer(required=True)
    
    @validates("size")
    def validate_size(self, value):
        # 5MB size limit (5 * 1024 * 1024 bytes)
        max_size = 5 * 1024 * 1024
        if value > max_size:
            raise ValidationError(f"Image size exceeds the 5MB limit. Current size: {value / (1024 * 1024):.2f}MB")
    
    @validates("content_type")
    def validate_content_type(self, value):
        allowed_types = ["image/jpeg", "image/png", "image/jpg", "image/gif"]
        if value not in allowed_types:
            raise ValidationError(f"Invalid image type. Allowed types: {', '.join(allowed_types)}")
        

# Create schema instances
business_image_schema = BusinessImageSchema()
business_specific_image_schema = BusinessSpecificImageSchema()
business_images_schema = BusinessImageSchema(many=True)

class BusinessListingSchema(Schema):
    from app.location.schema import LocationSchema
    
    class Meta:
        model = BusinessListing
        load_instance = True 
        sqla_session = db.session  
        fields = ("uuid", "name", "price",  "location",
                "is_verified", "for_rent", "is_negotiable", "is_urgent",
                "description", "deal", "view_count",
                "is_active", "is_approved", "is_expired", 
                "is_pending", "is_sold", "is_rejected",
                "created_by_name", "updated_by_name", 
                "created_at", "updated_at", "user_uuid", "agent_uuid",
                "images", "tags", "backup_phone_number", 
                "want_to_buy", "category_uuid", "category_name",
                "category_id", "user_id", "agent_assigned_id", "location_id",
                "financial_facts", "detailed_information", "backup_phone_number", "business_email",
                "created_by", "updated_by")

    # Mark fields as read-only (dump-only)
    name = fields.String(required=True) 
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    location = fields.Nested(LocationSchema, exclude=("created_at", "updated_at"))
    images = fields.Nested(BusinessSpecificImageSchema, many=True, dump_only=True, required=False)

    tags = fields.List(
        fields.Nested(BusinessTagSchema(only=("tag_name","uuid"))),
        required=False,
        allow_none=True,
        load_default=list
    )
    
    category_uuid = fields.Method("get_category_uuid", dump_only=True)
    category_name = fields.Method("get_category_name", dump_only=True)
    created_by_name = fields.Method("get_created_by_name", dump_only=True)
    updated_by_name = fields.Method("get_updated_by_name", dump_only=True)
    
    is_approved = fields.Boolean(dump_only=True) 
    is_expired = fields.Boolean(dump_only=True) 
    is_pending = fields.Boolean(dump_only=True) 
    is_sold = fields.Boolean(dump_only=True) 
    is_rejected = fields.Boolean(dump_only=True)
    
    agent_uuid = fields.Method("get_agent_uuid", dump_only=True)
    user_uuid = fields.Method("get_user_uuid", dump_only=True)

    @validates("name")
    def validate_name(self, value):
        """
        Custom validation for the 'name' field to ensure uniqueness.
        """
        existing_listing = BusinessListing.query.filter_by(name=value).first()
        if existing_listing:
            raise ValidationError(f"The name '{value}' already exists. Please choose another name.")

    @validates("category_id")
    def validate_category(self, value):
        existing_category= Category.query.filter_by(id=value).first()
        if not existing_category:
            raise ValidationError("Category does not exists.")
       
    @validates("deal")
    def validate_deal_type(self, value):
        valid_types = DEALS
        if value.upper() not in valid_types:
            raise ValidationError(f"Invalid deal type. Valid types are: {', '.join(valid_types)}")
        return value
    
    @pre_load
    def process_name(self, data, **kwargs):
        """
        Convert the category to uppercase before validation and saving.
        """
        if "name" in data and isinstance(data["name"], str):
            data["name"] = data["name"].upper()
        return data
    
    def get_category_name(self, obj):
        return str(obj.category.name) if obj.category else None
    
    def get_category_uuid(self, obj):
        return str(obj.category.uuid) if obj.category else None
    
    def get_user_uuid(self, obj):
        return str(obj.user.uuid) if obj.user else None
    
    def get_agent_uuid(self, obj):
        return str(obj.agent.uuid) if obj.agent else None
    
    def get_created_by_name(self, obj):
        if obj.created_by_user:
            first_name = obj.created_by_user.first_name or ""
            last_name = obj.created_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else "Unknown"
        return "Unknown"
    
    def get_updated_by_name(self, obj):
        if obj.updated_by_user:
            first_name = obj.updated_by_user.first_name or ""
            last_name = obj.updated_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else "Unknown"
        return "Unknown"
    
    @post_load
    def make_business_listing(self, data, **kwargs):
        if 'tags' in data and isinstance(data['tags'], list):
            tags_data = data.pop('tags', [])
            instance = BusinessListing(**data)
            # Process tags
            for tag_data in tags_data:
                tag_name = tag_data.get('tag_name')
                if tag_name:
                    tag_name = tag_name.lower().strip()
                    tag = BusinessTags.query.filter_by(tag_name=tag_name).first()
                    
                    if tag:
                        tag.tag_count = (tag.tag_count or 0) + 1  
                    else:
                        tag = BusinessTags(tag_name=tag_name, tag_count=1)
                        db.session.add(tag)
                    instance.tags.append(tag)     
            return instance
        return BusinessListing(**data)
    
    @post_dump
    def filter_listing(self, data, **kwargs):
        if "images" in data:
            data["images"] = [image for image in data["images"] if image.get("is_primary") is True]
            
        if data["category_id"]:
            parent_category = aliased(Category)
            _, parent_category = db.session.query(Category.name.label("category_name"), parent_category.name.label("parent_category_name")) \
                    .join(parent_category, Category.parent_id == parent_category.id, isouter=True) \
                    .filter(Category.id == data["category_id"]) \
                    .first()
            data["parent_category"] = parent_category

        fields_to_exclude = ["category_id", "user_id", "agent_assigned_id", "location_id",  \
            "financial_facts", "detailed_information", "backup_phone_number", "business_email", "created_by", "updated_by"]
        for field in fields_to_exclude:
            if field in data:
                del data[field]
        return data

    
class BusinessListingDetailSchema(Schema):
    from app.location.schema import LocationSchema
    
    class Meta:
        model = BusinessListing
        load_instance = False 
        sqla_session = db.session  
        fields = ("uuid", "name", "price",
                "created_at", "updated_at", "location",
                "is_active", "is_verified", "for_rent", 
                "view_count", "is_negotiable", "is_urgent",
                "description", "category_name", 
                "deal", "is_active", "is_expired",
                "created_by_user", "updated_by_name",
                "images", "business_email", "tags",
                "financial_facts", "detailed_information", "backup_phone_number",
                "firestore_details")  
    
    # Mark fields as read-only (dump-only)
    location = fields.Nested(LocationSchema, exclude=("created_at", "updated_at"))
    tags = fields.List(
        fields.Nested(BusinessTagSchema(only=("tag_name","uuid"))),
        required=False,
        allow_none=True,
        load_default=list
    )
    images = fields.Nested(business_image_schema, many=True, dump_only=True)
    category_name = fields.Method("get_category_name", dump_only=True)
    created_by_user = fields.Method("get_created_by_user", dump_only=True)
    updated_by_name = fields.Method("get_updated_by_name", dump_only=True)
    user_email = fields.Method("get_user_email", dump_only=True)
    user_address = fields.Method("get_user_address", dump_only=True)
    user_website = fields.Method("get_user_website", dump_only=True)
    user_phone_number = fields.Method("get_phone_numner", dump_only=True)
    firestore_details = fields.Method("get_firestore_details", dump_only=True)
    
    @validates("name")
    def validate_name(self, value):
        """
        Custom validation for the 'name' field to ensure uniqueness.
        """
        existing_listing = BusinessListing.query.filter_by(name=value).first()
        if existing_listing:
            raise ValidationError(f"The name '{value}' already exists. Please choose another name.")
    
    @validates("category_id")
    def validate_category(self, value):
        existing_category= Category.query.filter_by(id=value).first()
        if not existing_category:
            raise ValidationError("Category does not exists.")
        
    @validates("deal")
    def validate_deal_type(self, value):
        valid_types = DEALS
        if value.upper() not in valid_types:
            raise ValidationError(f"Invalid deal type. Valid types are: {', '.join(valid_types)}")
        return value
    
    @pre_load
    def process_name(self, data, **kwargs):
        """
        Convert the category to uppercase before validation and saving.
        """
        if "name" in data and isinstance(data["name"], str):
            data["name"] = data["name"].upper()
        return data
    
    def get_category_name(self, obj):
        return str(obj.category.name) if obj.category else None

    def get_firestore_details(self, obj):
        """
        Fetches the detailed financial and other information from Firestore
        for the given business listing.
        """
        if obj.uuid:
            details, status_code = get_business_listing_details(str(obj.uuid))
            if status_code == 200:
                return details
        return {} # Return an empty dictionary if no details are found or an error occurs
    
    def get_created_by_user(self, obj):
        if obj.user:
            first_name = obj.user.first_name or ""
            middle_name = obj.user.middle_name or ""
            last_name = obj.user.last_name or ""
            full_name = f"{first_name} {middle_name} {last_name}".strip()
            
            user_email = self.get_user_email(obj)
            user_address = self.get_user_address(obj)
            user_website = self.get_user_website(obj)
            user_phone_number = self.get_user_phone_number(obj)
            user_uuid = self.get_user_uuid(obj)
            user_profile_image = self.get_user_profile(obj)
            user_type = self.get_user_type(obj)

            # Return a dictionary with all relevant information
            return {
                "created_by_name": full_name if full_name else "Unknown",
                "user_email": user_email,
                "user_address": user_address,
                "user_website": user_website,
                "user_phone_number": user_phone_number,
                "user_uuid": user_uuid,
                "user_profile_image": user_profile_image,
                "user_type": user_type
            }
        return {
            "created_by_name": "Unknown",
            "user_email": None,
            "user_address": None,
            "user_website": None,
        }
    
    def get_updated_by_name(self, obj):
        if obj.updated_by_user:
            first_name = obj.updated_by_user.first_name or ""
            last_name = obj.updated_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else "Unknown"
        return "Unknown"
    
    def get_user_email(self, obj):
        return str(obj.user.email) if obj.user else None

    def get_user_address(self, obj):
        if obj.user:
            address_parts = [obj.user.postal_code, obj.user.state, obj.user.city]
            filtered_parts = [part for part in address_parts if part] 
            return ", ".join(filtered_parts) if filtered_parts else None
        return None
    
    def get_user_website(self, obj):
        return str(obj.user.website) if obj.user else None
    
    def get_user_phone_number(self, obj):
        return str(obj.user.phone_number) if obj.user else None
    
    def get_user_uuid(self, obj):
        return str(obj.user.uuid) if obj.user else None
    
    def get_user_profile(self, obj):
        return str(obj.user.profile_image) if obj.user else None

    def get_user_type(self, obj):
        return str(obj.user.user_type) if obj.user else None
    

class BusinessListingCreateCategorySchema(Schema):
    """
    Schema to create business listing
    """
    class Meta:
        model = Category
        load_instance = False
        sqla_session = db.session  
        fields = ("id", "name", "uuid", "parent_id", "subcategories")  
        
    id = fields.Integer(dump_only=True)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    subcategories = fields.List(fields.String(), required=False, load_default=list)
    # subcategories = fields.List(fields.String(), allow_none=True)
        
      
class BusinessListingCategorySchema(Schema):
    """
    Schema for business listing with subcategories
    """
    class Meta:
        model = Category
        load_instance = False
        sqla_session = db.session  
        fields = ("uuid", "name", "uuid", "subcategories", "category_image")  
        
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    category_image = fields.String(dump_only=True)
    subcategories = fields.List(fields.Nested(lambda: BusinessListingCategorySchema(only=("uuid", "name"))), dump_only=True)


class BusinessListingUpdateSchema(Schema):
    class Meta:
        model = BusinessListing
        load_instance = False
        sqla_session = db.session
        fields = ("uuid", "name", "price",  "location",
                "is_verified", "for_rent", "is_negotiable", "is_urgent",
                "description", "deal", "view_count",
                "is_active", "is_approved", "is_expired", 
                "is_pending", "is_sold", "is_rejected",
                "created_by_user", "updated_by_user", 
                "created_at", "updated_at", "user_uuid", "agent_uuid",
                "images", "tags", "backup_phone_number", 
                "want_to_buy", "category_uuid", "category_name",
                "category_id", "agent_assigned_id", "location_id",
                "financial_facts", "detailed_information", "backup_phone_number", "business_email",)

    # Read-only fields
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    # Related fields
    location = fields.Nested(LocationSchema)
    images = fields.Nested(business_image_schema, many=True, dump_only=True)

    # Writable/validatable fields
    tags = fields.List(
        fields.Nested(BusinessTagSchema(only=("tag_name", "uuid")), allow_none=True),
        required=False,
        allow_none=True,
        load_default=list
    )

    # Computed (custom) fields
    created_by_user = fields.Method("get_created_by_user", load_only=True)
    updated_by_user= fields.Method("get_updated_by_user", load_only=True)
    agent_uuid = fields.Method("get_agent_uuid", dump_only=True)

    def get_agent_uuid(self, obj):
        return str(obj.agent.uuid) if obj.agent else None
    
    @pre_load
    def normalize_name(self, data, **kwargs):
        """ Normalize name to uppercase if provided """
        if "name" in data and isinstance(data["name"], str):
            data["name"] = data["name"].strip().upper()
        return data

    @validates("name")
    def validate_name(self, value):
        """ Ensure name uniqueness """
        if BusinessListing.query.filter_by(name=value).first():
            raise ValidationError(f"The name '{value}' already exists. Please choose another name.")

    @validates("category_id")
    def validate_category(self, value):
        """ Ensure the category exists """
        if not Category.query.filter_by(id=value).first():
            raise ValidationError("Category does not exist.")

    @validates("deal")
    def validate_deal_type(self, value):
        """ Validate against allowed deal types """
        if value.upper() not in DEALS:
            raise ValidationError(f"Invalid deal type. Valid types are: {', '.join(DEALS)}")

    def get_created_by_user(self, obj):
        """ Aggregate creator info """
        if obj.created_by_user:
            return self._build_user_info(obj.created_by_user)
        return self._default_user_info("name")

    def get_updated_by_user(self, obj):
        """ Aggregate updater info """
        if obj.updated_by_user:
            return self._build_user_info(obj.updated_by_user, prefix="name")
        return self._default_user_info("name")

    def _build_user_info(self, user_obj, prefix="name"):
        full_name = f"{user_obj.first_name or ''} {user_obj.last_name or ''}".strip()
        return {
            prefix: full_name or "Unknown",
            "user_email": user_obj.email,
            "user_address": self._format_address(user_obj),
            "user_website": user_obj.website,
            "user_phone_number": user_obj.phone_number,
            "user_uuid": user_obj.uuid
        }

    def _default_user_info(self, prefix):
        return {
            prefix: "Unknown",
            "user_email": None,
            "user_address": None,
            "user_website": None,
            "user_phone_number": None
        }

    def _format_address(self, user_obj):
        """ Format user's address from available parts """
        parts = [user_obj.postal_code, user_obj.state, user_obj.city]
        return ", ".join(part for part in parts if part) or None
    
    
    @post_dump
    def filter_listing(self, data, **kwargs):
        fields_to_exclude = ["category_id", "user_id", "agent_assigned_id", "location_id"]
        for field in fields_to_exclude:
            if field in data:
                del data[field]
        return data


from app.user.constants import USER_TYPE 
class PostAgentSchema(Schema):
    class Meta:
        model = BusinessListing
        load_instance = True
        sqla_session = db.session

        fields = ("uuid", "name", "created_at", "updated_at",
                  "is_expired", "for_rent", "is_negotiable", "is_urgent",
                  "description", "category_id", "deal", "updated_by_name",
                  "additional_note","agent_commision", "agent_status", "post_created_by_user",
                  "agent_assigned_id", "user_id", "created_by", "updated_by")  
    
    # Required fields
    name = fields.String(required=True)
    description = fields.String(required=True)
    agent_commision = fields.String(required=True)
    for_rent = fields.Boolean(required=False, default=False)
    agent_assigned_id = fields.Integer(required=True)  # Added this field
    
    # Optional fields
    additional_note = fields.String(required=False, allow_none=True)
    
    # System fields
    user_id = fields.Integer()
    created_by = fields.Integer()
    updated_by = fields.Integer()
    
    # Read-only fields
    id = fields.Integer(dump_only=True)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    @validates('name')
    def validate_name(self, value):
        if BusinessListing.query.filter_by(name=value).first():
            raise ValidationError('This title name already exists')
        return value
    
    @pre_load
    def process_name(self, data, **kwargs):
        """Convert name to uppercase"""
        if "name" in data and isinstance(data["name"], str):
            data["name"] = data["name"].upper()
        return data
    
    @validates('agent_assigned_id')
    def validate_agent(self, value):
        from app.user.models import User
        agent = User.query.filter_by(id=value, user_type=USER_TYPE[1]).first()
        if not agent:
            raise ValidationError('Invalid agent ID or user is not an agent')
        return value
    
    @validates('agent_status')
    def validate_deal_type(self, value):
        valid_types = AGENT_STATUS
        if value.upper() not in valid_types:
            raise ValidationError(f"Invalid agent status type. Valid types are: {', '.join(valid_types)}")
        return value

    # Add UUID fields for relationships
    location_uuid = fields.String(load_only=True, required=False)
    category_uuid = fields.String(load_only=True, required=False)
    agent_uuid = fields.String(load_only=True, required=False)

    @pre_load
    def process_uuids(self, data, **kwargs):
        """Convert UUIDs to IDs before validation"""
        if "location_uuid" in data:
            location = Location.query.filter_by(uuid=data["location_uuid"]).first()
            if location:
                data["location_id"] = location.id
            del data["location_uuid"]

        if "category_uuid" in data:
            category = Category.query.filter_by(uuid=data["category_uuid"]).first()
            if category:
                data["category_id"] = category.id
            del data["category_uuid"]

        if "agent_uuid" in data:
            from app.user.models import User
            agent = User.query.filter_by(uuid=data["agent_uuid"]).first()
            if agent:
                data["agent_assigned_id"] = agent.id
            del data["agent_uuid"]

        return data

    post_created_by_user = fields.Method("get_created_by_name", dump_only=True)

    def get_created_by_name(self, obj):
        if obj.created_by_user:
            first_name = obj.created_by_user.first_name or ""
            last_name = obj.created_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            
            return {
                "name": full_name if full_name else "Unknown",
                "uuid": str(obj.created_by_user.uuid) if obj.created_by_user.uuid else None,
                "profile_image": str(obj.created_by_user.profile_image) if obj.created_by_user.profile_image else None,
                "email": str(obj.created_by_user.email) if obj.created_by_user.email else None,
                "phone_number": str(obj.created_by_user.phone_number) if obj.created_by_user.phone_number else None
            }
        return {
            "name": "Unknown",
            "uuid": None,
            "profile_image": None,
            "email": None,
            "phone_number": None
        }

class PostAgentDetailSchema(Schema):
    class Meta:
        model = BusinessListing
        load_instance = True
        sqla_session = db.session

        fields = ("uuid", "name", "created_at", "updated_at",
                  "is_expired", "for_rent", "is_negotiable", "is_urgent",
                  "description", "category_id", "deal", "updated_by_name",
                  "additional_note","agent_commision", "agent_status", "post_created_by_user")  
        
    post_created_by_user = fields.Method("get_created_by_name", dump_only=True)

    def get_created_by_name(self, obj):
        if obj.created_by_user:
            first_name = obj.created_by_user.first_name or ""
            last_name = obj.created_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            
            return {
                "name": full_name if full_name else "Unknown",
                "uuid": str(obj.created_by_user.uuid) if obj.created_by_user.uuid else None,
                "profile_image": str(obj.created_by_user.profile_image) if obj.created_by_user.profile_image else None,
                "email": str(obj.created_by_user.email) if obj.created_by_user.email else None,
                "phone_number": str(obj.created_by_user.phone_number) if obj.created_by_user.phone_number else None
            }
        return {
            "name": "Unknown",
            "uuid": None,
            "profile_image": None,
            "email": None,
            "phone_number": None
        }
        
    