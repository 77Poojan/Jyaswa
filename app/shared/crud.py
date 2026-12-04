from app.shared.database import db
from datetime import datetime
from flask import jsonify
from sqlalchemy.exc import SQLAlchemyError
import traceback

# Create
def create(data, model_name, schema):
    try:
        model_data = model_name(**data)
        db.session.add(model_data)
        db.session.commit()
        return jsonify({"details": schema.dump(model_data)}), 201

    except SQLAlchemyError as e:
        traceback.print_exc()
        db.session.rollback()
        return jsonify({"error": "Database error occurred."}), 400

# Get by ID 
def get_by_id(model_data_id, model_name):
    return model_name.query.get(model_data_id)

# Get by UUID
def get_by_uuid(model_data_uuid, model_name):
    return model_name.query.filter_by(uuid=model_data_uuid).first()

# Update
def update(model_data, data):
    for key, value in data.items():
        setattr(model_data, key, value)
    if model_data.updated_at:
        model_data.updated_at = datetime.now()
    db.session.commit()
    return model_data

# Delete
def delete(model_data):
    db.session.delete(model_data)
    db.session.commit()
