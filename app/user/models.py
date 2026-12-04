import uuid
from datetime import datetime

from sqlalchemy import event, func, Numeric
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.blog.models import Blog, BlogComment
from app.business_listing.models import BusinessListing
from app.shared.database import db


class Package(db.Model):
    __tablename__ = "packages"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, default=lambda: str(uuid.uuid4()))
    is_active = db.Column(db.Boolean, default=True)

    user_package = db.relationship("User", back_populates="package", uselist=False)
    package_type = db.Column(db.String(20), nullable=True)
    price_per_month = db.Column(Numeric(10, 2), nullable=False, default=0.00)
    price_per_year = db.Column(Numeric(10, 2), nullable=False, default=0.00)

    postings_per_week = db.Column(db.Integer, nullable=False, default=0)
    multiple_images = db.Column(db.Boolean, default=False)
    multiple_videos = db.Column(db.Boolean, default=False)
    featured_listings = db.Column(db.Boolean, default=False)
    badge_listings = db.Column(db.Boolean, default=False)
    membership_listings = db.Column(db.Boolean, default=False)
    advertise_listings = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    session = db.Column(db.String(255), nullable=True, unique=True)

    __table_args__ = (db.UniqueConstraint("id", name="unique_user_package"),)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=True)
    middle_name = db.Column(db.String(50), nullable=True)
    last_name = db.Column(db.String(50), nullable=True)
    uuid = db.Column(db.String(36), unique=True, default=lambda: str(uuid.uuid4()))
    email = db.Column(db.String(255), nullable=False)
    email_verified = db.Column(db.Boolean, default=False)
    password = db.Column(db.String(255), nullable=False)
    country = db.Column(db.String(50), nullable=True)
    phone_number = db.Column(db.String(15), nullable=True)
    state = db.Column(db.String(50), nullable=True)
    city = db.Column(db.String(50), nullable=True)
    postal_code = db.Column(db.String(50), nullable=True)
    profile_image = db.Column(db.String(255), nullable=True)

    user_type = db.Column(db.String(255), nullable=False, default="USER")
    user_verified = db.Column(db.Boolean, default=False)
    is_root_user = db.Column(db.Boolean, default=False)
    is_blocked = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=False)
    is_member = db.Column(db.Boolean, default=False)
    blocked_reason = db.Column(db.String(250), nullable=True)

    root_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    root_user = db.relationship(
        "User",
        foreign_keys=[root_user_id],
        backref=db.backref("sub_users", remote_side=[id]),
    )

    total_failed_login_attempts = db.Column(db.Integer, default=0)
    first_login_attempt_datetime = db.Column(db.DateTime, nullable=True)
    last_login_attempt_datetime = db.Column(db.DateTime, nullable=True)

    password_reset_token = db.Column(db.String(10), nullable=True)
    password_reset_token_time = db.Column(db.DateTime, nullable=True)
    password_reset_task_id = db.Column(db.String(50), nullable=True)

    email_verification_code = db.Column(db.String(6), nullable=True)
    email_verification_code_time = db.Column(db.DateTime, nullable=True)

    otp = db.Column(db.String(5), nullable=True)
    otp_uuid = db.Column(db.String(36), nullable=True)
    skip_otp = db.Column(db.Boolean, default=False)
    otp_task_id = db.Column(db.String(36), nullable=True)

    jwt_secret = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    is_social_auth_login = db.Column(db.Boolean, default=False)
    social_auth = db.Column(db.String(255), nullable=True)

    facebook_url = db.Column(db.String(255), nullable=True)
    instagram_url = db.Column(db.String(255), nullable=True)
    youtube_url = db.Column(db.String(255), nullable=True)
    tiktok_url = db.Column(db.String(255), nullable=True)
    linkedin_url = db.Column(db.String(255), nullable=True)
    twitter_url = db.Column(db.String(255), nullable=True)

    business_listings = db.relationship(
        "BusinessListing",
        foreign_keys=[BusinessListing.user_id],
        back_populates="user",
        cascade="all, delete-orphan",
    )
    assigned_business_listings = db.relationship(
        "BusinessListing",
        foreign_keys=[BusinessListing.agent_assigned_id],
        back_populates="agent",
        cascade="all, delete-orphan",
    )
    blogs = db.relationship(
        "Blog",
        foreign_keys=[Blog.user_id],
        back_populates="user",
        cascade="all, delete-orphan",
    )
    wishlisted_businesses = db.relationship(
        "BusinessListing",
        foreign_keys=[BusinessListing.user_wishlist_id],
        back_populates="user_wishlist",
        lazy="dynamic",
    )
    viewed_business_listings = db.relationship(
        "BusinessListing",
        secondary="business_listing_views",
        back_populates="viewed_by_users",
    )

    faqs = db.relationship(
        "FAQ", back_populates="user", cascade="all, delete-orphan"
    )
    legal_advices = db.relationship(
        "LegalAdvices",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    tips = db.relationship(
        "Tips", back_populates="user", cascade="all, delete-orphan"
    )
    events = db.relationship(
        "Event", back_populates="user", cascade="all, delete-orphan"
    )

    average_rating = db.Column(Numeric(10, 2), default=0.0)
    total_ratings = db.Column(db.Integer, default=0)

    website = db.Column(db.String(255), nullable=True)
    biography = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    created_business_listings = db.relationship(
        "BusinessListing",
        foreign_keys=[BusinessListing.created_by],
        back_populates="created_by_user",
    )
    updated_business_listings = db.relationship(
        "BusinessListing",
        foreign_keys=[BusinessListing.updated_by],
        back_populates="updated_by_user",
    )

    created_blog_listings = db.relationship(
        "Blog", foreign_keys=[Blog.created_by], back_populates="blog_created_by_user"
    )
    updated_blog_listings = db.relationship(
        "Blog", foreign_keys=[Blog.updated_by], back_populates="blog_updated_by_user"
    )

    created_blog_comment = db.relationship(
        "BlogComment",
        foreign_keys=[BlogComment.created_by],
        back_populates="comment_created_by_user",
    )
    updated_blog_comment = db.relationship(
        "BlogComment",
        foreign_keys=[BlogComment.updated_by],
        back_populates="comment_updated_by_user",
    )

    package_id = db.Column(db.Integer, db.ForeignKey("packages.id"), nullable=True)
    package = db.relationship("Package", back_populates="user_package")

    __table_args__ = (
        db.UniqueConstraint("user_type", "email", name="unique_user_type_email"),
        db.Index("idx_email_user_type", "email", "user_type"),
    )

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

    def set_password(self, password):
        self.password = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password, password)

    def can_rate_agent(self, agent_id):
        return (
            self.user_type != "AGENT"
            and not self.ratings_given.filter_by(agent_id=agent_id).first()
        )

    def get_rating_for_agent(self, agent_id):
        return self.ratings_given.filter_by(agent_id=agent_id).first()

    @validates("email")
    def _normalize_email(self, key, value):
        """Ensure email is normalized before storage"""
        if value is None:
            return None
        return value.strip().lower()


class UserRating(db.Model):
    __tablename__ = "user_ratings"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(
        db.String(36),
        unique=True,
        nullable=False,
        default=lambda: str(uuid.uuid4()),
    )

    agent_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    rater_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    rating = db.Column(db.Float, nullable=False)
    review = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)

    agent = db.relationship(
        "User",
        foreign_keys=[agent_id],
        backref=db.backref("ratings_received", lazy="dynamic"),
    )
    rater = db.relationship(
        "User",
        foreign_keys=[rater_id],
        backref=db.backref("ratings_given", lazy="dynamic"),
    )

    __table_args__ = (
        db.UniqueConstraint("agent_id", "rater_id", name="unique_user_rating"),
    )

    @validates("rating")
    def validate_rating(self, key, value):
        if not (0 <= value <= 5):
            raise ValueError("Rating must be between 0 and 5")
        return value

    def __str__(self):
        return f"Rating: {self.rating} by {self.rater.email} for {self.agent.email}"


@event.listens_for(UserRating, "before_insert")
@event.listens_for(UserRating, "before_update")
def validate_rating_users(mapper, connection, target):
    agent = db.session.get(User, target.agent_id)
    rater = db.session.get(User, target.rater_id)

    if agent is None or rater is None:
        raise ValueError("Agent and rater must exist.")
    if agent.user_type != "AGENT":
        raise ValueError("Only agents can receive ratings")
    if rater.user_type == "AGENT":
        raise ValueError("Agents cannot give ratings")


def _update_average_rating(connection, agent_id):
    stmt = db.session.query(
        func.avg(UserRating.rating).label("average"),
        func.count(UserRating.id).label("count"),
    ).filter(UserRating.agent_id == agent_id)

    result = stmt.first()

    connection.execute(
        User.__table__.update()
        .where(User.id == agent_id)
        .values(average_rating=result.average or 0.0, total_ratings=result.count or 0)
    )


@event.listens_for(UserRating, "after_insert")
@event.listens_for(UserRating, "after_update")
@event.listens_for(UserRating, "after_delete")
def update_average_rating(mapper, connection, target):
    _update_average_rating(connection, target.agent_id)


class BlacklistToken(db.Model):
    __tablename__ = "blacklist_tokens"

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(500), unique=True, nullable=False)
    added_on = db.Column(db.DateTime, default=datetime.now)

    def __repr__(self):
        return f"<BlacklistToken id={self.id}>"
