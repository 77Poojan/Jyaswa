import uuid
from datetime import datetime

from sqlalchemy import func

from app.shared.database import db


class Location(db.Model):
    __tablename__ = "locations"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    country = db.Column(db.String(36), nullable=True)
    state = db.Column(db.String(36), nullable=True)
    city = db.Column(db.String(36), nullable=True)
    postal_code = db.Column(db.String(36), nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=True)
    geohash = db.Column(db.String(12), nullable=True)
    location_image = db.Column(db.String(255), nullable=True)
    business_listings = db.relationship(
        "BusinessListing", back_populates="location", lazy="select"
    )

    def __str__(self):
        return f"{self.country} {self.city}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

    @staticmethod
    def get_all_countries():
        return Location._get_unique_values(Location.country)

    @staticmethod
    def get_all_states():
        return Location._get_unique_values(Location.state)

    @staticmethod
    def get_all_cities():
        return Location._get_unique_values(Location.city)

    @staticmethod
    def _get_unique_values(field):
        return (
            db.session.query(func.min(Location.uuid), field)
            .filter(field.isnot(None))
            .group_by(field)
            .order_by(field.asc())
            .all()
        )
