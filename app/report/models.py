import uuid
from datetime import datetime

from app.report.constants import REPORT_TYPE, STATE
from app.shared import db


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(
        db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4())
    )
    title = db.Column(db.String(255), nullable=False)
    type = db.Column(db.String(50), nullable=False, default=REPORT_TYPE[0])
    description = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )
    reported_by = db.Column(db.String(36), nullable=False)
    reported_to = db.Column(db.String(36), nullable=False)
    business_uuid = db.Column(db.String(36), nullable=True)
    status = db.Column(db.String(50), nullable=False, default=STATE[0])

    def __str__(self):
        return f"{self.title}"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()
