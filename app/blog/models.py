import uuid
from datetime import datetime

from app.shared.database import db


class Blog(db.Model):
    __tablename__ = "blogs"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    text = db.Column(db.String(250), nullable=True)
    title = db.Column(db.String(250), nullable=True)
    slug = db.Column(db.String(100), nullable=True)
    blog_tag = db.Column(db.String(100), nullable=True)
    is_active = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user = db.relationship(
        "User", foreign_keys=[user_id], lazy="joined", back_populates="blogs"
    )

    # Add created_by and updated_by fields
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    blog_created_by_user = db.relationship(
        "User", foreign_keys=[created_by], back_populates="created_blog_listings"
    )

    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    blog_updated_by_user = db.relationship(
        "User", foreign_keys=[updated_by], back_populates="updated_blog_listings"
    )

    images = db.relationship(
        "BlogImage", back_populates="blog", cascade="all, delete-orphan"
    )

    comments = db.relationship(
        "BlogComment", back_populates="blog", cascade="all, delete-orphan"
    )

    is_legal = db.Column(db.Boolean, default=False)

    def __str__(self):
        return f"{self.user_id} blog {self.id}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class BlogImage(db.Model):
    __tablename__ = "blog_images"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500), nullable=False)  # URL in Digital Ocean Spaces
    size = db.Column(db.Integer, nullable=False)  # Size in bytes
    content_type = db.Column(db.String(100), nullable=False)  # MIME type
    is_primary = db.Column(db.Boolean, default=False)  # Flag for primary image
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    # Foreign key relationship with Blog
    blog_id = db.Column(db.Integer, db.ForeignKey("blogs.id"), nullable=False)
    blog = db.relationship("Blog", back_populates="images")

    def __str__(self):
        return f"{self.original_filename}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class BlogComment(db.Model):
    __tablename__ = "blog_comments"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    full_name = db.Column(db.String(255), nullable=True)
    email = db.Column(db.String(255), nullable=True)
    comment = db.Column(db.Text, nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    # Relationship with Blog
    blog_id = db.Column(db.Integer, db.ForeignKey("blogs.id"), nullable=False)
    blog = db.relationship("Blog", back_populates="comments")

    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    comment_created_by_user = db.relationship(
        "User", foreign_keys=[created_by], back_populates="created_blog_comment"
    )

    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    comment_updated_by_user = db.relationship(
        "User", foreign_keys=[updated_by], back_populates="updated_blog_comment"
    )

    def __str__(self):
        return f"Comment by {self.full_name} on blog {self.blog_id}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class FAQ(db.Model):
    __tablename__ = "faqs"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    question = db.Column(db.String(255), nullable=True)
    answer = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user = db.relationship("User", back_populates="faqs")

    def __str__(self):
        return f"{self.user_id} faq {self.id}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class LegalAdvices(db.Model):
    __tablename__ = "legal_advices"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    title = db.Column(db.String(255), nullable=True)
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user = db.relationship("User", back_populates="legal_advices")

    def __str__(self):
        return f"{self.user_id} legal advices {self.id}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class Tips(db.Model):
    __tablename__ = "tips"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    title = db.Column(db.String(255), nullable=True)
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user = db.relationship("User", back_populates="tips")

    def __str__(self):
        return f"{self.user_id} tips {self.id}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(255), nullable=True)
    address = db.Column(db.String(255), nullable=True)
    description = db.Column(db.String(255), nullable=True)
    event_date = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    user = db.relationship("User", back_populates="events")

    def __str__(self):
        return f"{self.user_id} events {self.id}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()
