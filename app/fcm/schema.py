import datetime

from marshmallow import Schema, fields


class LocationSchema(Schema):
    class Meta:
        fields = (
            "city",
            "country",
            "geohash",
            "id",
            "location_image",
            "postal_code",
            "state",
            "uuid",
        )


class NotificationSchema(Schema):
    class Meta:
        fields = (
            "id",
            "deal",
            "description",
            "created_at",
            "created_by_name",
            "backup_phone_number",
            "category_id",
            "category_name",
            "want_to_buy",
            "for_rent",
            "detailed_information",
            "financial_facts",
            "images",
            "location",
            "agent_assigned_id",
            "order",
            "per_page",
        )

    id = fields.String(required=False)
    deal = fields.String(required=False)
    description = fields.String(required=False)
    created_at = fields.DateTime(
        format="%a, %d %b %Y %H:%M:%S GMT",
        load_default=lambda: datetime.datetime.now(datetime.UTC),
    )
    created_by_name = fields.String(required=False)
    backup_phone_number = fields.String(allow_none=False)
    category_id = fields.String(allow_none=False)
    category_name = fields.String(allow_none=False)
    want_to_buy = fields.Boolean(required=False)
    for_rent = fields.Boolean(required=False)
    detailed_information = fields.String(allow_none=False)
    financial_facts = fields.String(allow_none=False)
    images = fields.List(fields.String(), required=False)
    location = fields.Nested(LocationSchema)
    agent_assigned_id = fields.String(allow_none=False)
    order = fields.Boolean(required=False)
    per_page = fields.Integer(required=False)
