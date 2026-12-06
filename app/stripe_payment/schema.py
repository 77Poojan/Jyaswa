from marshmallow import Schema, fields


# Define the Schema with Marshmallow
class PaymentSchema(Schema):
    amount = fields.Float(required=True)
    package = fields.String(required=True)
    package_type = fields.String(required=True)
    currency = fields.String(required=True)