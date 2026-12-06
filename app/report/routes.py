import logging

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy import or_
from sqlalchemy.exc import SQLAlchemyError

from app.business_listing.models import BusinessListing
from app.report.models import Report
from app.report.schema import ReportSchema
from app.shared import VARIABLES
from app.shared.crud import create, delete, get_by_uuid, update
from app.shared.jwt import jwt_validation
from app.shared.utils import apply_order_by
from app.user.constants import USER_TYPE
from app.user.permissions import is_user_active, is_user_admin

report_routes = Blueprint("report_routes", __name__)
logger = logging.getLogger(__name__)


def _pagination_values(params):
    page = max(1, int(params.pop(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"])))
    per_page = max(
        1, int(params.pop(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"]))
    )
    return page, per_page


def _paginate_reports(query, page, per_page):
    total_items = query.order_by(None).count()
    reports = query.offset((page - 1) * per_page).limit(per_page).all()
    return {
        "total_items": total_items,
        "total_pages": (total_items + per_page - 1) // per_page,
        "current_page": page,
        "per_page": per_page,
        "data": ReportSchema(many=True).dump(reports),
    }


@report_routes.route("/create/", methods=["POST"])
@is_user_active
def create_report():
    """
    Create a new report for the provided business
    """
    try:
        # Get the user that is logged in
        user = jwt_validation()
        if not user:
            return jsonify({"error": "User is unauthorized to create a report."}), 401

        # Get the data from the POST request
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "No data provided."}), 400

        data["reported_by"] = user.uuid

        if str(data.get("type", "")).upper() == "BUSINESS":
            business = get_by_uuid(data.get("business_uuid"), BusinessListing)
            if not business:
                return jsonify({"error": "Business not found."}), 400
            data["reported_to"] = business.user.uuid

        # Load the data using the ReportSchema
        schema = ReportSchema()
        report_data = schema.load(data)

        # Create the report
        return create(report_data, Report, schema)

    except ValidationError as e:
        return jsonify({"error": str(e)}), 400
    except (SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to create report")
        return jsonify({"error": "An error occurred while creating record."}), 400


@report_routes.route("/<string:report_uuid>/", methods=["GET"])
@is_user_active
def get_report_by_uuid(report_uuid):
    """
    Retrieve a report by its UUID.

    Args:
        report_uuid (str): The unique identifier of the report to be retrieved.

    Returns:
        JSON response with the report details if successful,
        or an error message if the report is not found or an error occurs.
    """
    # Validate and retrieve the current user
    current_user = jwt_validation()

    # Retrieve the report by UUID
    report = get_by_uuid(report_uuid, Report)

    if not report:
        # Return an error if the report is not found
        return jsonify({"error": "Report record not found."}), 400

    # Check if the user is authorized to view the report
    if (
        report.reported_by != current_user.uuid
        and current_user.user_type != USER_TYPE[2]
    ):
        return jsonify({"error": "You are not authorized to view this report."}), 403

    # Dump the report data into a JSON object using the ReportSchema
    schema = ReportSchema()
    return jsonify({"details": schema.dump(report)}), 200


@report_routes.route("/update/<string:uuid>/", methods=["PATCH"])
@is_user_active
def update_report(uuid):
    """
    Update a specific report by UUID.

    Args:
        uuid (str): The unique identifier of the report to be updated.

    Returns:
        JSON response with the updated report details if successful,
        or an error message if the report is not found or an error occurs.
    """
    try:
        # Validate and retrieve the current user
        current_user = jwt_validation()

        # Retrieve the report by UUID
        report_to_update = get_by_uuid(uuid, Report)
        if not report_to_update:
            return jsonify({"error": "Report record not found."}), 400

        # Check if the user is authorized to update the report
        if (
            report_to_update.reported_by != current_user.uuid
            and current_user.user_type != USER_TYPE[2]
        ):
            return jsonify(
                {"error": "You are not authorized to update this report."}
            ), 403

        # Get the data from the request JSON body
        request_data = request.get_json(silent=True)
        if not isinstance(request_data, dict):
            return jsonify({"error": "A JSON object is required."}), 400

        schema = ReportSchema()
        validated_data = schema.load(request_data, partial=True)

        # Update the report with the validated data
        updated_report = update(report_to_update, validated_data)

        # Return the updated report in the response
        return jsonify({"details": schema.dump(updated_report)}), 200

    except ValidationError as validation_error:
        # Handle validation errors
        return jsonify({"error": str(validation_error)}), 400
    except (SQLAlchemyError, TypeError, ValueError) as error:
        logger.exception("Failed to update report")
        return jsonify(
            {
                "error": "An error occurred while updating the report record.",
                "message": str(error),
            }
        ), 500


@report_routes.route("/delete/<string:uuid>/", methods=["DELETE"])
@is_user_active
def delete_report(uuid):
    """
    Delete a specific report record by UUID.

    Args:
        uuid (str): The unique identifier of the report to be deleted.

    Returns:
        JSON response with a success message if the report is successfully deleted,
        or an error message if the report is not found or an error occurs.
    """
    current_user = jwt_validation()

    # Retrieve the report by UUID
    report_data = get_by_uuid(uuid, Report)
    if not report_data:
        return jsonify({"error": "Report record not found."}), 400

    #  Check if the user is authorized to delete the report
    if (
        report_data.reported_by != current_user.uuid
        and current_user.user_type != USER_TYPE[2]
    ):
        return jsonify({"error": "You are not authorized to delete this report."}), 403

    # Delete the report record
    delete(report_data)

    # Return a success message
    return jsonify({"details": "Report record deleted successfully."}), 204


@report_routes.get("/")
@is_user_admin
def list_report():
    """
    Endpoint to search and retrieve report with pagination and sorting.

    Query Parameters:
        search (str): Search string for report title and type
        order_by (str): Sort by created_at (default: created_at)
        page (int): Page number (default: 1)
        per_page (int): Number of items per page (default: 10)
    """
    try:
        params = request.args.to_dict()
        page, per_page = _pagination_values(params)
        order_by = params.pop(VARIABLES["ORDER_BY"], "created_at")
        search = params.pop(VARIABLES["SEARCH_BY"], "").strip()

        query = Report.query

        if search:
            query = query.filter(
                or_(
                    Report.title.ilike(f"%{search}%"),
                    Report.type.ilike(f"%{search}%"),
                )
            )

        valid_fields = ["created_at", "title"]
        query = apply_order_by(query, order_by, Report, valid_fields)
        if query is None:
            return jsonify({"error": "Invalid order_by parameter"}), 400

        return jsonify(_paginate_reports(query, page, per_page)), 200

    except (SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to retrieve reports")
        return jsonify({"error": "Error retrieving reports."}), 400


@report_routes.get("/specific-user/")
@is_user_active
def user_reports():
    user = jwt_validation()
    if not user:
        return jsonify({"error": "User is unauthorized to list reports."}), 401

    try:
        page, per_page = _pagination_values(request.args.to_dict())

        query = Report.query.filter_by(reported_by=user.uuid).order_by(
            Report.created_at.desc()
        )
        return jsonify(_paginate_reports(query, page, per_page)), 200

    except (SQLAlchemyError, TypeError, ValueError) as error:
        logger.exception("Failed to retrieve user reports")
        return jsonify(
            {"error": "Error retrieving user reports.", "message": str(error)}
        ), 400
