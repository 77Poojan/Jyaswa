from app.user.models import User
from app.business_listing.models import BusinessListing
from marshmallow_sqlalchemy import SQLAlchemyAutoSchema


# # User model serializer
class ByAdminUserUpdateSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = False
        fields = (
            "user_verified",
            "email_verified",
            "is_active",
            "is_blocked",
            "blocked_reason",
        )


# # User list serializer
class ByAdminUserListSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = False
        fields = (
            "uuid",
            "email",
            "first_name",
            "middle_name",
            "last_name",
            "phone_number",
            "state",
            "city",
            "country",
            "is_active",
            "profile_image",
            "user_type",
            "created_at",
            "updated_at",
            "user_verified",
            "email_verified",
            "is_blocked",
            "blocked_reason",
        )


# # User detail serializer
class ByAdminUserDetailSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = False
        fields = (
            "first_name",
            "middle_name",
            "last_name",
            "uuid",
            "email",
            "phone_number",
            "country",
            "state",
            "city",
            "postal_code",
            "profile_image",
            "user_type",
            "created_at",
            "updated_at",
            "website",
            "biography",
            "facebook_url",
            "instagram_url",
            "youtube_url",
            "linkedin_url",
            "twitter_url",
            "tiktok_url",
            "user_verified",
            "email_verified",
            "is_active",
            "is_blocked",
            "blocked_reason",
        )


# # Business listing model serializer
class ByAdminBusinessListingSchema(SQLAlchemyAutoSchema):
    from app.location.schema import LocationSchema

    class Meta:
        model = BusinessListing
        load_instance = False
        fields = (
            "is_active",
            "is_approved",
            "is_expired",
            "is_pending",
            "is_sold",
            "is_rejected",
            "is_negotiable",
            "is_urgent",
            "is_verified",
            "for_rent",
            "agent_commision",
            "agent_assigned_id",
            "updated_by",
        )
