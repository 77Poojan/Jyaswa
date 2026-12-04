from flask import Blueprint, jsonify, request
from marshmallow import ValidationError

from app.blog.models import Event
from app.blog.schema import EventSchema
from app.shared import (
    apply_order_by,
    create,
    db,
    delete,
    get_by_uuid,
    jwt_validation,
    paginate_result,
    update,
)
from app.user.permissions import is_user_admin

event_routes = Blueprint("event_routes", __name__)


# Route to create a new events
@event_routes.route("/create/", methods=["POST"])
@is_user_admin
def create_tips_advice():
    try:
        user = jwt_validation()
        data = request.get_json()

        schema = EventSchema()
        tips_data = schema.load(data)
        tips_data["user_id"] = user.id
        return create(tips_data, Event, schema)

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while creating record."}), 400


# Route to get a tips by uuid
@event_routes.route("/<string:uuid>/", methods=["GET"])
@is_user_admin
def get_tips_advice(uuid):
    tips = get_by_uuid(uuid, Event)
    if not tips:
        return jsonify({"error": "tips record not found."}), 400
    schema = EventSchema()
    return jsonify({"details": schema.dump(tips)}), 200


# Route to update a tips by uuid
@event_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_admin
def update_tips_advice(uuid):
    tips = get_by_uuid(uuid, Event)
    if not tips:
        return jsonify({"error": "tips record not found."}), 400

    data = request.get_json()
    try:
        schema = EventSchema()
        tips_data = schema.load(data, partial=True)
        updated_tips = update(tips, tips_data)
        return jsonify({"details": schema.dump(updated_tips)}), 200

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except Exception:
        return jsonify({"error": "An error occurred while updating tips record."}), 400


# Route to delete a tips by uuid
@event_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_admin
def delete_tips_advice(uuid):
    tips_data = get_by_uuid(uuid, Event)
    if not tips_data:
        return jsonify({"error": "tips record not found."}), 400

    delete(tips_data)
    return jsonify({"details": "tips record deleted successfully."}), 204


# Route to list all events
@event_routes.get("/")
@is_user_admin
def list_events():
    """
    Endpoint to search and retrieve events with pagination and sorting.

    Query Parameters:
        search (str): Search string for title and description
        order_by (str): Sort by created_at (default: created_at)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)
    """
    try:
        params = request.args.to_dict()
        page = int(params.pop("page", 1))
        per_page = int(params.pop("per_page", 10))
        order_by = params.pop("order_by", "created_at")
        search = params.pop("search", "").strip()

        # Base query
        query = Event.query

        # Apply search filter if provided
        if search:
            query = query.filter(
                db.or_(
                    Event.name.ilike(f"%{search}%"),
                    Event.address.ilike(f"%{search}%"),
                    Event.description.ilike(f"%{search}%"),
                )
            )

        # Apply ordering
        valid_fields = ["created_at", "title"]
        query = apply_order_by(query, order_by, Event, valid_fields)
        if not query:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        events = query.all()

        # Format blog data
        events_list = [
            {
                "uuid": event.uuid,
                "title": event.name,
                "address": event.address,
                "description": event.description,
                "is_active": event.is_active,
                "created_at": event.created_at,
                "event_creator_name": (
                    f"{event.user.first_name} {event.user.last_name}"
                    if event.user
                    else None
                ),
            }
            for event in events
        ]

        paginated_result = paginate_result(events_list, page, per_page)
        return jsonify({"details": paginated_result}), 200

    except Exception as e:
        return jsonify({"error": "Error searching blogs", "message": str(e)}), 400
