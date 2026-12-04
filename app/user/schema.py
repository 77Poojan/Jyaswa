import app, random, uuid, string
from app.user import User, USER_TYPE
from app.user.utils import send_otp_verification
from app.tasks.tasks import release_new_user_otp
from app.shared import db, VARIABLES
from marshmallow import fields, validates, ValidationError
from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from sqlalchemy import func


# # Use explict signal
from blinker import Namespace

signals = Namespace()
user_registered = signals.signal("user-registered")
user_registered.connect(send_otp_verification)


# # Generate unique otp for each newuser
def generate_unique_otp() -> str:
    """
    Generate a unique 5-digit OTP.

    The OTP is generated randomly and checked against the database to ensure it is unique.
    """
    while True:
        otp = str(random.randint(10000, 99999))
        if not User.query.filter_by(otp=otp).first():
            return otp


# # Generate otp uuid for user tracking
def generate_otp_uuid() -> str:
    """
    Generate a UUID for OTP tracking.

    The UUID is generated randomly and checked against the database to ensure it is unique.
    """
    while True:
        uuid_str = str(uuid.uuid4())
        if not User.query.filter_by(otp_uuid=uuid_str).first():
            return uuid_str


# # Function to generate a random token
def generate_reset_token() -> str:
    """Generate a random 10-character token"""
    chars = string.ascii_letters + string.digits
    while True:
        token = "".join(random.choices(chars, k=10))
        if not User.query.filter_by(password_reset_token=token).first():
            return token


# # User model serializer
class UserSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = False
        sqla_session = db.session
        fields = (
            "first_name",
            "middle_name",
            "last_name",
            "uuid",
            "email",
            "user_verified",
            "email_verified",
            "country",
            "phone_number",
            "state",
            "city",
            "is_active",
            "is_root_user",
            "postal_code",
            "profile_image",
            "user_type",
            "password",
            "created_at",
            "updated_at",
            "otp_uuid",
            "website",
            "biography",
            "facebook_url",
            "instagram_url",
            "youtube_url",
            "linkedin_url",
            "twitter_url",
            "tiktok_url",
        )

    # Mark password as load-only (only for input, not for serialization)
    password = fields.Str(load_only=True)  # Password is write-only, never serialized
    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    is_active = fields.Boolean(dump_only=True)
    is_root_user = fields.Boolean(dump_only=True)
    created_at = fields.DateTime(load_only=True)
    updated_at = fields.DateTime(load_only=True)
    user_verified = fields.Boolean(dump_only=True)

    @validates("password")
    def validate_password(self, value):
        if not any(not char.isalpha() and not char.isdigit() for char in value):
            raise ValidationError(
                "Password must contain at least one special character"
            )
        if len(value) < 8:
            raise ValidationError("Password must be at least 8 characters long")
        return value

    @validates("user_type")
    def validate_user_type(self, value):
        valid_types = USER_TYPE
        if value not in valid_types:
            raise ValidationError(
                f"Invalid user type. Valid types are: {', '.join(valid_types)}"
            )
        return value

    @validates("email")
    def validate_email(self, value):
        value = value.strip()
        if User.query.filter(func.lower(User.email).ilike(func.lower(value))).first():
            raise ValidationError("A user with this email already exists.")
        return value.lower()

    def create_user(self, data):
        try:
            if isinstance(data, dict):
                user = User(**data)
                user.set_password(data["password"])
                if user.user_type == USER_TYPE[1]:
                    user.is_active = True
                    user.user_verified = True
                    user.is_root_user = True
                    user.email_verified = True
                    user.skip_otp = True
                    db.session.add(user)
                    db.session.commit()
                    return user

                else:
                    db.session.add(user)
                    user.otp = generate_unique_otp()
                    user.otp_uuid = generate_otp_uuid()
                    task = release_new_user_otp.apply_async(
                        args=(user.id,), countdown=VARIABLES["NEW_USER_OTP_EXPIRE_TIME"]
                    )  # Expire OTP
                    user.otp_task_id = task.id
                    user_registered.send(app, user=user)
                    db.session.commit()
                    return user

            else:
                raise ValidationError("Invalid data format. Expected a dictionary.")

        except Exception as e:
            raise ValidationError("Error creating user record.")


# # User model serializer
class UserUpdateSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = False
        sqla_session = db.session
        fields = (
            "uuid",
            "first_name",
            "middle_name",
            "last_name",
            "email",
            "user_verified",
            "email_verified",
            "country",
            "phone_number",
            "state",
            "city",
            "is_active",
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
        )

    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    # is_active = fields.Boolean(dump_only=True)
    created_at = fields.DateTime(load_only=True)
    updated_at = fields.DateTime(load_only=True)
    # user_verified = fields.Boolean(dump_only=True)
    email_verified = fields.Boolean(dump_only=True)
    user_type = fields.String(dump_only=True)

    @validates("email")
    def validate_email(self, value):
        if User.query.filter(func.lower(User.email).ilike(func.lower(value))).first():
            raise ValidationError("A user with this email already exists.")
        return value


# # User model serializer
class UserDetailSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = False
        sqla_session = db.session
        fields = (
            "first_name",
            "middle_name",
            "last_name",
            "uuid",
            "email",
            "country",
            "phone_number",
            "state",
            "city",
            "is_active",
            "postal_code",
            "profile_image",
            "user_type",
            "password",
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
        )

    # Mark password as load-only (only for input, not for serialization)
    password = fields.Str(load_only=True)  # Password is write-only, never serialized
    # Mark fields as read-only (dump-only)
    uuid = fields.String(dump_only=True)
    is_active = fields.Boolean(dump_only=True)
    is_root_user = fields.Boolean(dump_only=True)
    created_at = fields.DateTime(load_only=True)
    updated_at = fields.DateTime(load_only=True)
    user_verified = fields.Boolean(dump_only=True)
