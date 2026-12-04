from marshmallow import fields, Schema, validates, ValidationError
from app.shared.database import db
from app.user.models import Package


class PackageSchema(Schema):
    class Meta:
        model = Package
        load_instance = True
        sqla_session = db.session
        fields = (
            "uuid",
            "user_id",
            "package_type",
            "price_per_month",
            "price_per_year",
            "postings_per_week",
            "multiple_images",
            "multiple_videos",
            "featured_listings",
            "badge_listings",
            "membership_listings",
            "advertise_listings",
            "created_at",
            "updated_at",
            "session",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    # Define the remaining load_only
    price_per_month = fields.Decimal(required=True)
    price_per_year = fields.Decimal(required=True)
    postings_per_week = fields.Integer(required=True)
    package_type = fields.String(required=True)
    user_id = fields.Integer(load_only=True)
    multiple_images = fields.Boolean(load_only=True)
    multiple_videos = fields.Boolean(load_only=True)
    featured_listings = fields.Boolean(load_only=True)
    badge_listings = fields.Boolean(load_only=True)
    membership_listings = fields.Boolean(load_only=True)
    advertise_listings = fields.Boolean(load_only=True)

    @validates("package_type")
    def validate_package_type(self, value):
        """
        Custom validation for the 'package_type' field to ensure uniqueness.
        """
        existing_package = Package.query.filter(
            Package.package_type.ilike(value)
        ).first()
        if existing_package:
            raise ValidationError(
                f"The name '{value}' already exists. Please choose another package type."
            )


class PackageListSchema(Schema):
    class Meta:
        model = Package
        load_instance = False
        sqla_session = db.session
        fields = (
            "id",
            "uuid",
            "package_type",
            "price_per_month",
            "created_at",
            "updated_at",
        )

    # Mark fields as read-only (dump-only)
    id = fields.Integer(dump_only=True)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    # Define the remaining fields
    package_type = fields.String(required=True)
    price_per_month = fields.Decimal(required=True)
