from marshmallow import Schema, ValidationError, fields, validates

from app.blog.models import FAQ, Blog, BlogComment, BlogImage, Event, LegalAdvices, Tips
from app.shared.database import db


class BlogImageSchema(Schema):
    class Meta:
        model = BlogImage
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "filename",
            "original_filename",
            "url",
            "size",
            "content_type",
            "is_primary",
            "created_at",
            "updated_at",
            "blog_id",
        )

    # Mark fields as read-only (dump-only)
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
            raise ValidationError(
                "Image size exceeds the 5MB limit. "
                f"Current size: {value / (1024 * 1024):.2f}MB"
            )

    @validates("content_type")
    def validate_content_type(self, value):
        allowed_types = ["image/jpeg", "image/png", "image/jpg", "image/gif"]
        if value not in allowed_types:
            raise ValidationError(
                f"Invalid image type. Allowed types: {', '.join(allowed_types)}"
            )


class BlogSpecificFieldImageSchema(Schema):
    class Meta:
        model = BlogImage
        load_instance = False
        sqla_session = db.session
        fields = ("uuid", "is_primary", "url")

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    url = fields.String(dump_only=True)
    is_primary = fields.Boolean(default=False)


# Create schema instances
blog_image_schema = BlogSpecificFieldImageSchema()
blog_images_schema = BlogImageSchema(many=True)


class BlogCommentSchema(Schema):
    class Meta:
        model = BlogComment
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "full_name",
            "email",
            "comment",
            "is_active",
            "created_at",
            "updated_at",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class BlogCommentDetailSchema(Schema):
    class Meta:
        model = BlogComment
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "comment",
            "is_active",
            "created_at",
            "updated_at",
            "comment_created_by_user",
            "comment_updated_by_user",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    comment_created_by_user = fields.Method("get_created_by_name", dump_only=True)
    comment_updated_by_user = fields.Method("get_updated_by_name", dump_only=True)

    def get_created_by_name(self, obj):
        if obj.comment_created_by_user:
            first_name = obj.comment_created_by_user.first_name or ""
            last_name = obj.comment_created_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return {
                "full_name": full_name if full_name else "Unknown",
                "email": obj.comment_created_by_user.email or None,
                "profile_pic": obj.comment_created_by_user.profile_image or None,
            }
        return {"full_name": "Unknown", "email": None, "profile_pic": None}

    def get_updated_by_name(self, obj):
        if obj.comment_updated_by_user:
            first_name = obj.comment_updated_by_user.first_name or ""
            last_name = obj.comment_updated_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else "Unknown"
        return "Unknown"


class BlogSchema(Schema):
    class Meta:
        model = Blog
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "text",
            "title",
            "slug",
            "blog_tag",
            "is_active",
            "created_at",
            "updated_at",
            "images",
            "is_legal",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    images = fields.Nested(blog_image_schema, many=True, dump_only=True, required=False)

    blog_tag = fields.Method(
        serialize="get_blog_tag",
        deserialize="load_blog_tag",
        required=False,
        allow_none=True,
        load_default=list,
    )

    is_legal = fields.Boolean(required=False, default=False)

    def get_blog_tag(self, obj):
        if obj.blog_tag:
            return [
                tag.strip(
                    " {}[]"
                )  # Remove spaces, curly braces, and brackets from both ends
                for tag in obj.blog_tag.split(",")
                if tag.strip(" {}[]")
            ]
        return []

    def load_blog_tag(self, value):
        if isinstance(value, list):
            return ",".join([tag.strip() for tag in value if tag.strip()])
        elif isinstance(value, str):
            value = value.strip("{}[] ")
            return ",".join([tag.strip() for tag in value.split(",") if tag.strip()])
        return ""

    @validates("title")
    def validate_title(self, value):
        """
        Custom validation for the 'title' field to ensure uniqueness, case-insensitive.
        """
        existing_listing = Blog.query.filter(
            db.func.lower(Blog.title) == value.lower()
        ).first()
        print(existing_listing)
        if existing_listing:
            raise ValidationError(
                f"The title '{value}' already exists. Please choose another title."
            )


class BlogDetailSchema(Schema):
    class Meta:
        model = Blog
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "text",
            "title",
            "slug",
            "blog_tag",
            "is_active",
            "created_at",
            "updated_at",
            "images",
            "blog_created_by_user",
            "blog_updated_by_user",
            "comment_count",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    images = fields.Nested(blog_image_schema, many=True, dump_only=True, required=False)
    blog_created_by_user = fields.Method("get_created_by_name", dump_only=True)
    blog_updated_by_user = fields.Method("get_updated_by_name", dump_only=True)
    comment_count = fields.Method("get_comment_count", dump_only=True)

    blog_tag = fields.Method(
        serialize="get_blog_tag",
        deserialize="load_blog_tag",
        required=False,
        allow_none=True,
        load_default=list,
    )

    def get_blog_tag(self, obj):
        if obj.blog_tag:
            return [
                tag.strip(
                    " {}[]"
                )  # Remove spaces, curly braces, and brackets from both ends
                for tag in obj.blog_tag.split(",")
                if tag.strip(" {}[]")
            ]
        return []

    def load_blog_tag(self, value):
        if isinstance(value, list):
            return ",".join([tag.strip() for tag in value if tag.strip()])
        elif isinstance(value, str):
            value = value.strip("{}[] ")
            return ",".join([tag.strip() for tag in value.split(",") if tag.strip()])
        return ""

    def get_created_by_name(self, obj):
        if obj.blog_created_by_user:
            first_name = obj.blog_created_by_user.first_name or ""
            last_name = obj.blog_created_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else "Unknown"
        return "Unknown"

    def get_updated_by_name(self, obj):
        if obj.blog_updated_by_user:
            first_name = obj.blog_updated_by_user.first_name or ""
            last_name = obj.blog_updated_by_user.last_name or ""
            full_name = f"{first_name} {last_name}".strip()
            return full_name if full_name else "Unknown"
        return "Unknown"

    def get_comment_count(self, obj):
        """Get the total count of active comments for this blog"""
        return len(obj.comments)


class FaqSchema(Schema):
    class Meta:
        model = FAQ
        load_instance = False
        sqla_session = db.session
        fields = ("uuid", "question", "answer", "is_active", "created_at", "updated_at")

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    @validates("question")
    def validate_question(self, value):
        """
        Validate that the question is unique, ignoring case.
        """
        existing_listing = FAQ.query.filter(
            db.func.lower(FAQ.question) == value.lower()
        ).first()
        if existing_listing:
            raise ValidationError(
                f"The question '{value}' already exists. "
                "Please choose another question."
            )


class LegalAdviceSchema(Schema):
    class Meta:
        model = LegalAdvices
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "title",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    @validates("title")
    def validate_title(self, value):
        """
        Custom validation for the 'title' field to ensure uniqueness, case-insensitive.
        """
        existing_listing = LegalAdvices.query.filter(
            db.func.lower(LegalAdvices.title) == value.lower()
        ).first()
        if existing_listing:
            raise ValidationError(
                f"The title '{value}' already exists. Please choose another title."
            )


class LegalSchema(Schema):
    class Meta:
        model = Blog
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "text",
            "title",
            "slug",
            "is_active",
            "created_at",
            "updated_at",
            "images",
            "is_legal",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    images = fields.Nested(blog_image_schema, many=True, dump_only=True, required=False)

    is_legal = fields.Boolean(required=False, default=False)

    @validates("title")
    def validate_title(self, value):
        """
        Custom validation for the 'title' field to ensure uniqueness, case-insensitive.
        """
        existing_listing = Blog.query.filter(
            db.func.lower(Blog.title) == value.lower()
        ).first()
        print(existing_listing)
        if existing_listing:
            raise ValidationError(
                f"The title '{value}' already exists. Please choose another title."
            )


class TipSchema(Schema):
    class Meta:
        model = Tips
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "title",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    @validates("title")
    def validate_title(self, value):
        """
        Custom validation for the 'title' field to ensure uniqueness, case-insensitive.
        """
        existing_listing = Tips.query.filter(
            db.func.lower(Tips.title) == value.lower()
        ).first()
        if existing_listing:
            raise ValidationError(
                f"The title '{value}' already exists. Please choose another title."
            )


class EventSchema(Schema):
    class Meta:
        model = Event
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "name",
            "address",
            "description",
            "event_date",
            "is_active",
            "created_at",
            "updated_at",
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    @validates("name")
    def validate_name(self, value):
        """
        Custom validation for the 'name' field to ensure uniqueness, case-insensitive.
        """
        existing_listing = Event.query.filter(
            db.func.lower(Event.name) == value.lower()
        ).first()
        if existing_listing:
            raise ValidationError(
                f"The event name '{value}' already exists. Please choose another name."
            )
