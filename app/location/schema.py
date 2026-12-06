from marshmallow import Schema, fields


class LocationSchema(Schema):
    uuid = fields.String(dump_only=True)
    state = fields.String(required=True)
    city = fields.String(required=True)
    country = fields.String(required=True)
    postal_code = fields.String(required=True)
    geohash = fields.String(required=False, allow_none=True)
    location_image = fields.String(required=False, allow_none=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)


class LocationBusinessListingInheritSchema(Schema):
    id = fields.Integer(dump_only=True)
    uuid = fields.String(dump_only=True)
    name = fields.String()
    user_id = fields.Integer()
    price = fields.Float()
    created_at = fields.DateTime()
    updated_at = fields.DateTime()
    location_id = fields.Integer()
    location = fields.Nested(LocationSchema, dump_only=True, allow_none=True)
    agent_assigned_id = fields.Integer(allow_none=True)
    is_verified = fields.Boolean()
    for_rent = fields.Boolean()
    view_count = fields.Integer()
    is_negotiable = fields.Boolean()
    is_urgent = fields.Boolean()
    description = fields.String()


class LocationBusinessListingSchema(Schema):
    uuid = fields.String(dump_only=True)
    state = fields.String()
    city = fields.String()
    country = fields.String()
    postal_code = fields.String()
    geohash = fields.String()
    business_listings = fields.Nested(
        LocationBusinessListingInheritSchema,
        many=True,
        exclude=("location", "location_id"),
    )
