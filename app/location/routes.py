import logging

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy import func, or_
from sqlalchemy.exc import SQLAlchemyError

from app.location.models import Location
from app.location.schema import LocationBusinessListingSchema, LocationSchema
from app.shared import VARIABLES, create, db, delete, get_by_uuid, update
from app.user.permissions import is_user_active, is_user_admin

logger = logging.getLogger(__name__)

location_routes = Blueprint("location", __name__)


@location_routes.route("/create/", methods=["POST"])
@is_user_admin
def create_location():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required."}), 400

    try:
        schema = LocationSchema()
        location_data = schema.load(data)
        existing_location = Location.query.filter_by(
            country=location_data["country"],
            state=location_data["state"],
            city=location_data["city"],
            postal_code=location_data["postal_code"],
        ).first()

        if existing_location:
            raise ValidationError("Location with this record already exists.")
        return create(location_data, Location, schema)

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except (SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to create location")
        return jsonify({"error": "An error occurred while creating record."}), 400


@location_routes.route("/business-listing/", methods=["GET"])
def get_business_counts():
    """
    Get the count of business listings per location.
    """
    try:
        from app.business_listing.models import BusinessListing

        page = max(
            1, int(request.args.get(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"]))
        )
        per_page = max(
            1,
            int(request.args.get(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"])),
        )
        search = request.args.get("search", "").strip()

        query = db.session.query(
            Location.id,
            Location.uuid,
            Location.city,
            Location.state,
            Location.country,
            Location.location_image,
            func.count(BusinessListing.id).label("business_count"),
        ).join(BusinessListing, Location.id == BusinessListing.location_id)

        if search:
            query = query.filter(
                or_(
                    Location.city.ilike(f"%{search}%"),
                    Location.state.ilike(f"%{search}%"),
                    Location.country.ilike(f"%{search}%"),
                    Location.postal_code.ilike(f"%{search}%"),
                )
            )

        grouped_query = query.group_by(Location.id)
        total_items = grouped_query.order_by(None).count()
        results = (
            grouped_query.order_by(
                func.count(BusinessListing.id).desc(), Location.id.asc()
            )
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        data = [
            {
                "id": row.id,
                "uuid": row.uuid,
                "city": row.city,
                "state": row.state,
                "country": row.country,
                "location_image": row.location_image,
                "business_count": row.business_count,
            }
            for row in results
        ]
        return (
            jsonify(
                {
                    "total_items": total_items,
                    "total_pages": (total_items + per_page - 1) // per_page,
                    "current_page": page,
                    "per_page": per_page,
                    "data": data,
                }
            ),
            200,
        )

    except (SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to retrieve location business counts")
        return jsonify({"error": "An error occurred while fetching record(s)."}), 400


@location_routes.route("/business-listing/<string:uuid>/", methods=["GET"])
def get_location_business_listing(uuid):
    """
    Get the count of business listings per location.
    """
    try:
        location = get_by_uuid(uuid, Location)
        if not location:
            return jsonify({"error": "Location record not found."}), 400
        schema = LocationBusinessListingSchema()
        return jsonify({"details": schema.dump(location)}), 200

    except (SQLAlchemyError, TypeError, ValueError, ValidationError):
        logger.exception("Failed to retrieve location business listings")
        return jsonify({"error": "An error occurred while fetching record(s)."}), 400


@location_routes.route("/<string:uuid>/", methods=["GET"])
@is_user_active
def get_location(uuid):
    try:
        location = get_by_uuid(uuid, Location)
        if not location:
            return jsonify({"error": "Location record not found."}), 400

        schema = LocationSchema()
        location_data = schema.dump(location)

        return jsonify(
            {
                "details": {
                    **location_data,
                    "location_image": location.location_image,
                }
            }
        ), 200

    except (SQLAlchemyError, TypeError, ValueError, ValidationError) as error:
        logger.exception("Failed to retrieve location")
        return jsonify(
            {
                "error": "An error occurred while fetching location record.",
                "message": str(error),
            }
        ), 400


@location_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_admin
def update_location(uuid):
    try:
        location = get_by_uuid(uuid, Location)
        if not location:
            return jsonify({"error": "Location record not found."}), 400

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "A JSON object is required."}), 400

        schema = LocationSchema()
        location_data = schema.load(data, partial=True)
        updated_location = update(location, location_data)
        return jsonify({"details": schema.dump(updated_location)}), 200

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except (SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to update location")
        return jsonify(
            {"error": "An error occurred while updating location record."}
        ), 400


@location_routes.route(
    "/delete/<string:uuid>/", methods=["DELETE"], endpoint="delete_Location"
)
@is_user_admin
def delete_location(uuid):
    try:
        location_data = get_by_uuid(uuid, Location)
        if not location_data:
            return jsonify({"error": "Location record not found."}), 404

        delete(location_data)
        return jsonify({"details": "Location record deleted successfully."}), 200

    except SQLAlchemyError:
        logger.exception("Failed to delete location")
        return jsonify(
            {"error": "An error occurred while deleting this location record."}
        ), 400


@location_routes.route("/all/", methods=["GET"])
def get_all_locations():
    countries = Location.get_all_countries()
    states = Location.get_all_states()
    cities = Location.get_all_cities()

    countries_list = [{"uuid": country[0], "name": country[1]} for country in countries]
    states_list = [{"uuid": state[0], "name": state[1]} for state in states]
    cities_list = [{"uuid": city[0], "name": city[1]} for city in cities]

    return jsonify(
        {"countries": countries_list, "states": states_list, "cities": cities_list}
    ), 200


@location_routes.route("/countries/", methods=["GET"])
def get_all_countries():
    countries = Location.get_all_countries()
    countries_list = [country[1] for country in countries]
    return jsonify(countries_list), 200


@location_routes.route("/states/", methods=["GET"])
def get_all_states():
    states = Location.get_all_states()
    states_list = [state[1] for state in states]
    return jsonify(states_list), 200


@location_routes.route("/cities/", methods=["GET"])
def get_all_cities():
    cities = Location.get_all_cities()
    cities_list = [city[1] for city in cities]
    return jsonify(cities_list), 200
