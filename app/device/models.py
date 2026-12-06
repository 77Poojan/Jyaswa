import uuid
from datetime import datetime
from app.shared.database import db 


class Device(db.Model):
    __tablename__ = "devices" 

    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), default=lambda: str(uuid.uuid4()))
    user_uuid = db.Column(db.String(36), nullable=True, unique=False)
    device_id = db.Column(db.String(255), nullable=False, unique=True)
    fcm_token = db.Column(db.String(255), nullable=False, unique=True)
    token_type = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=True, default=datetime.now)
    updated_at = db.Column(db.DateTime, nullable=True, default=datetime.now, onupdate=datetime.now)
    
    def __str__(self):
        return f"{self.device_id}=device_id"
    
    def __init__(self, **kwargs):
        super(Device, self).__init__(**kwargs)
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()
