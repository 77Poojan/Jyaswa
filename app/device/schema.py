from marshmallow import fields, Schema
from app.shared.database import db
from app.device.models import Device
from marshmallow import fields, validates, ValidationError
from app.device.constants import TOKEN_TYPE

class DeviceSchema(Schema):
    class Meta:
        model = Device
        load_instance = False 
        sqla_session = db.session  
        fields = ("uuid", "device_id", "fcm_token", "token_type", "created_at", "updated_at", "user_uuid")
        
    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    device_id = fields.String(required=True)
    fcm_token = fields.String(required=True)
    created_at = fields.DateTime(load_only=True)
    updated_at = fields.DateTime(load_only=True)

    @validates("token_type")
    def validate_user_type(self, value):
        if not value:
            raise ValidationError('token_type is required')
        
        token_type = value.upper()
        if token_type not in TOKEN_TYPE:
            raise ValidationError(f'Invalid token_type. Must be one of: {", ".join(TOKEN_TYPE)}')
        return token_type

device_schema = DeviceSchema()
devices_schema = DeviceSchema(many=True)