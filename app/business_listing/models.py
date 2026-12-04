import uuid
from app.shared import db 
from datetime import datetime, timezone
from sqlalchemy import CheckConstraint


class BusinessListing(db.Model):
    __tablename__ = "business_listings" 

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(50), nullable=True)
    
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)
    previous_price = db.Column(db.Float, nullable=True)
    price = db.Column(db.Float, nullable=True)
    description = db.Column(db.String(400), nullable=True)
    financial_facts = db.Column(db.Text, nullable=True)
    detailed_information = db.Column(db.Text, nullable=True)
    backup_phone_number = db.Column(db.String(15), nullable=True)
    business_email = db.Column(db.String(255), nullable=True, unique=True)
    website = db.Column(db.String(255), nullable=True)

    is_active = db.Column(db.Boolean, default=False)
    is_approved = db.Column(db.Boolean, default=False)
    is_expired = db.Column(db.Boolean, default=False)
    by_buyer = db.Column(db.Boolean, default=False)
    is_pending = db.Column(db.Boolean, default=False)
    is_sold = db.Column(db.Boolean, default=False)
    is_rejected = db.Column(db.Boolean, default=False)
    is_negotiable = db.Column(db.Boolean, default=False)
    is_urgent = db.Column(db.Boolean, default=False)
    is_verified = db.Column(db.Boolean, default=False)
    for_rent = db.Column(db.Boolean, default=False)
    want_to_buy = db.Column(db.Boolean, default=False)
    agent_status = db.Column(db.String(20), default="PENDING", nullable=True)

    additional_note = db.Column(db.String(255), nullable=True)
    agent_commision = db.Column(db.String(255), nullable=True)

    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_by_user = db.relationship("User", foreign_keys=[created_by], back_populates="created_business_listings")
    
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    updated_by_user = db.relationship("User", foreign_keys=[updated_by], back_populates="updated_business_listings")
  
    user_wishlist_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    user_wishlist = db.relationship("User", foreign_keys=[user_wishlist_id], back_populates="wishlisted_businesses")
    
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)  # The main foreign key for business owner
    agent_assigned_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True) # The main foreign key for agent assigned by business owner
    
    user = db.relationship("User", foreign_keys=[user_id], back_populates="business_listings")  # Main relationship with User
    agent = db.relationship("User", foreign_keys=[agent_assigned_id], back_populates="assigned_business_listings")  # Relationship for agent

    location_id = db.Column(db.Integer, db.ForeignKey("locations.id", ondelete="SET NULL"), nullable=True)  # The main foreign key for location
    location = db.relationship("Location", foreign_keys=[location_id], back_populates="business_listings")  # Main relationship with location
    images = db.relationship("BusinessImage", back_populates="business_listing", cascade="all, delete-orphan")
    tags = db.relationship("BusinessTags", back_populates="business_listing", cascade="all, delete-orphan")

    category_id = db.Column(db.Integer, db.ForeignKey("business_listing_categories.id"), nullable=True)
    category = db.relationship("Category", back_populates="business_listings")
    
    viewed_by_users = db.relationship("User", secondary="business_listing_views", back_populates="viewed_business_listings")

    def __str__(self):
        return f"{self.name}"
 
    # Enforce a check constraint for the price to be greater than 10
    __table_args__ = (
        CheckConstraint("price >= 10", name="check_price_range"),
    )
    
    def __init__(self, **kwargs):
        super(BusinessListing, self).__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()


class BusinessImage(db.Model):
    __tablename__ = "business_images"
    
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36),  default=lambda: str(uuid.uuid4()))
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500), nullable=False)  # URL in Digital Ocean Spaces
    size = db.Column(db.Integer, nullable=False)  # Size in bytes
    content_type = db.Column(db.String(100), nullable=False)  # MIME type
    is_primary = db.Column(db.Boolean, default=False)  # Flag for primary image
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    
    # Foreign key relationship with BusinessListing
    business_listing_id = db.Column(db.Integer, db.ForeignKey("business_listings.id"), nullable=False)
    business_listing = db.relationship("BusinessListing", back_populates="images")

    def __str__(self):
        return f"{self.original_filename}"

    def __init__(self, **kwargs):
        super(BusinessImage, self).__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()
            
            
class Category(db.Model):
    __tablename__ = "business_listing_categories"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(100), nullable=False, unique=True)
    parent_id = db.Column(db.Integer, db.ForeignKey("business_listing_categories.id"), nullable=True)

    # Self-referential relationship for subcategories
    subcategories = db.relationship("Category", backref=db.backref("parent", remote_side=[id]), lazy=True, foreign_keys=[parent_id])
    business_listings = db.relationship("BusinessListing", back_populates="category", lazy=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    category_image = db.Column(db.String(255), nullable=True)
    
    def __init__(self, **kwargs):
        super(Category, self).__init__(**kwargs)  # Corrected line
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()
    
    # Helper method to get root categories
    @classmethod
    def get_parents(cls):
        return cls.query.filter(cls.parent_id.is_(None)).all()
    
    def __repr__(self):
        return f"<Category {self.name} (Parent ID: {self.parent_id})>"

    # # Helper method to count business listings
    def total_business_listings(self):
        return len(self.business_listings)
    
    # # Helper method to recursively count business listings for both parent and subcategories
    @classmethod
    def count_business_listings(cls, category):
        # Count business listings with specific conditions
        count = len([
                listing for listing in category.business_listings 
                if listing.is_active 
                and listing.is_verified 
                and listing.is_approved 
                and not listing.is_rejected
                and not listing.is_expired
            ])
        
        # Recursively count business listings for subcategories
        for subcategory in category.subcategories:
            count += cls.count_business_listings(subcategory)  # Recursive call for each subcategory
        
        return count

    # # Method to get categories (parent only)  and their total business listings count (including subcategories)
    @classmethod
    def get_categories_with_parent_and_listing_count(cls):
        categories = cls.query.filter(cls.parent_id.is_(None)).all()  # Get all root categories
        result = []
        
        for category in categories:
            # Use the helper method to count business listings including those in subcategories
            business_listings_count = cls.count_business_listings(category)
            result.append({
                "uuid":category.uuid,
                "name":category.name,
                "category_image": category.category_image,
                "business_listing_count" : business_listings_count
            })
            # Sort the result by business listing count in descending order
            result.sort(key=lambda x: x["business_listing_count"], reverse=True)
            
        return result
    
    
    # # Method to get categories with subcateogries and their total business listings count (including subcategories)
    @classmethod
    def get_categories_with_subcategories_and_listing_count(cls):
        categories = cls.query.filter(cls.parent_id.is_(None)).all()  # Get all root categories
        result = []
        
        for category in categories:
            # Use the helper method to count business listings including those in subcategories
            business_listings_count = cls.count_business_listings(category)
            subcategories = [{"uuid": subcategory.uuid, "name": subcategory.name} for subcategory in category.subcategories]
            
            result.append({
                "uuid": category.uuid,
                "name": category.name,
                "category_image": category.category_image,
                "business_listing_count" : business_listings_count,
                "subcategories": subcategories
            })
            # Sort the result by business listing count in descending order
            result.sort(key=lambda x: x["business_listing_count"], reverse=True)
        
        return result
    

    # # Helper method to recursively get business listing details for both parent and subcategories
    @classmethod
    def get_business_listings_details(cls, category):
        business_details = []
        for listing in category.business_listings:
            business_details.append({
                "business_name": listing.name,
                "business_uuid": listing.uuid,
                "business_description": listing.description  # Assuming a "description" field exists
            })
        
        # Recursively get business listings for subcategories
        for subcategory in category.subcategories:
            business_details.extend(cls.get_business_listings_details(subcategory))  # Recursive call for each subcategory
        
        return business_details

    # # Class method to get business listing details for root categories and their subcategories
    @classmethod
    def get_business_listings_details_with_root_categories(cls):
        categories = cls.query.filter(cls.parent_id.is_(None)).all()  # Get all root categories
        result = []
        
        for category in categories:
            business_listings_details = cls.get_business_listings_details(category)  # Get all business listings details
 
            result.append({
                category.uuid: category.name,
                "business_listing_data" : business_listings_details
            })
            
        return result
    
    
class BusinessListingView(db.Model):
    __tablename__ = "business_listing_views"

    business_listing_id = db.Column(db.Integer, db.ForeignKey('business_listings.id'), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    viewed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<BusinessListingView business_listing_id={self.business_listing_id}, user_id={self.user_id}, viewed_at={self.viewed_at}>"
    
    
class BusinessTags(db.Model):
    __tablename__ = "business_tags"
    
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36),  default=lambda: str(uuid.uuid4()))
    tag_name = db.Column(db.String(255), nullable=False)
    tag_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    
    # Foreign key relationship with BusinessListing
    business_listing_id = db.Column(db.Integer, db.ForeignKey("business_listings.id"), nullable=True)
    business_listing = db.relationship("BusinessListing", back_populates="tags")

    def __str__(self):
        return f"{self.tag_name}"

    def __init__(self, **kwargs):
        super(BusinessTags, self).__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()