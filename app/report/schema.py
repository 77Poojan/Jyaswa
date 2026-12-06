from marshmallow import Schema, ValidationError, fields, pre_load, validates

from app.report.constants import REPORT_TYPE, STATE


def _normalize_report_values(data):
    if not isinstance(data, dict):
        return data

    normalized_data = data.copy()
    for field_name in ("type", "status"):
        value = normalized_data.get(field_name)
        if isinstance(value, str):
            normalized_data[field_name] = value.upper()
    return normalized_data


class ReportSchema(Schema):
    uuid = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)
    title = fields.String(required=True)
    business_uuid = fields.String(required=False)
    description = fields.String(required=True)
    type = fields.String(required=True)
    status = fields.String(required=True)
    reported_by = fields.String(required=True)
    reported_to = fields.String(required=False)

    @pre_load
    def normalize_report_values(self, data, **kwargs):
        if kwargs.get("many") and isinstance(data, list):
            return [_normalize_report_values(item) for item in data]
        return _normalize_report_values(data)

    @validates("type")
    def validate_type(self, value):
        if value not in REPORT_TYPE:
            raise ValidationError(
                f"Invalid report type. Must be one of: {', '.join(REPORT_TYPE)}."
            )

    @validates("status")
    def validate_status(self, value):
        if value not in STATE:
            raise ValidationError(
                f"Invalid status. Must be one of: {', '.join(STATE)}."
            )

    @validates("title")
    def validate_title(self, value):
        if len(value) < 10:
            raise ValidationError("Title must be at least 10 characters long.")
        if len(value) > 250:
            raise ValidationError("Title must be at most 250 characters long.")

    @validates("description")
    def validate_description(self, value):
        if len(value) < 10:
            raise ValidationError("Description must be at least 10 characters long.")
        if len(value) > 600:
            raise ValidationError("Description must be at most 600 characters long.")

    @validates("business_uuid")
    def validate_business_uuid(self, value):
        if value is None:
            return

        from app.business_listing.models import BusinessListing

        business = BusinessListing.query.filter_by(uuid=value).first()
        if not business:
            raise ValidationError(f"Business Listing {value} does not exist.")
