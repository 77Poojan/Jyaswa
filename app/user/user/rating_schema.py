from marshmallow import fields, validates, ValidationError
from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from app.shared.database import db
from app.user.models import UserRating, User


# # User rating schema
class UserRatingSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = UserRating
        load_instance = True
        sqla_session = db.session
        include_fk = True

    agent_uuid = fields.Method("get_agent_uuid", dump_only=True)
    rater_uuid = fields.Method("get_rater_uuid", dump_only=True)
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    agent_name = fields.Method("get_agent_name", dump_only=True)
    rater_name = fields.Method("get_rater_name", dump_only=True)
    review = fields.String(required=False)

    def get_agent_uuid(self, obj):
        return str(obj.agent.uuid) if obj.agent else None

    def get_rater_uuid(self, obj):
        return str(obj.rater.uuid) if obj.rater else None

    def get_agent_name(self, obj):
        return str(obj.agent) if obj.agent else None

    def get_rater_name(self, obj):
        if obj.rater:
            first_name = obj.rater.first_name or ""
            last_name = obj.rater.last_name or ""
            email = obj.rater.email  # Ensure email is always available

            # If both names are empty, return only email
            full_name = f"{first_name} {last_name}".strip()
            return (
                email
                if not full_name or full_name == "None None"
                else f"{full_name} ({email})"
            )
        return None


class UserRatingListSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = UserRating
        load_instance = True
        sqla_session = db.session
        include_fk = True
        exclude = ("agent_id", "rater_id", "agent_name", "id")

    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    agent_name = fields.Method("get_agent_name", dump_only=True)
    rater_name = fields.Method("get_rater_name", dump_only=True)
    rater_image = fields.Method("get_rater_image", dump_only=True)

    def get_agent_name(self, obj):
        return str(obj.agent) if obj.agent else None

    def get_rater_name(self, obj):
        if obj.rater:
            first_name = obj.rater.first_name or ""
            last_name = obj.rater.last_name or ""
            email = obj.rater.email  # Ensure email is always available

            # If both names are empty, return only email
            full_name = f"{first_name} {last_name}".strip()
            return (
                email
                if not full_name or full_name == "None None"
                else f"{full_name} ({email})"
            )
        return None

    def get_rater_image(self, obj):
        if obj.rater:
            return obj.rater.profile_image
        return None
