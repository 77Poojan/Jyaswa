import logging
from flask import Blueprint, request, jsonify
from app.shared.jwt import jwt_validation
from app.shared.database import db
from app.user import User, UserRating, is_user_active
from app.user.user.rating_schema import UserRatingSchema, UserRatingListSchema
from marshmallow import ValidationError
from sqlalchemy.sql import func
from app.shared import VARIABLES, paginate_result

rating_user_routes = Blueprint("user_rating", __name__)
rating_schema = UserRatingSchema(exclude=["id", "agent_id", "rater_id"])
ratings_schema = UserRatingSchema(many=True, exclude=["id"])
rating_list_schema = UserRatingListSchema(many=True)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@rating_user_routes.post("/add/")
@is_user_active
def create_rating():
    """Create a new rating record."""
    try:
        data = request.get_json()
        current_user = jwt_validation()
        agent_id = data.get("agent_uuid")
        rating = data.get("rating")
        review = data.get("review")

        if not (agent_id and rating):
            return (
                jsonify(
                    {"error": "Missing required fields: rater_id, agent_id, rating"}
                ),
                400,
            )

        rater = User.query.filter_by(uuid=current_user.uuid).first()
        if not rater:
            return jsonify({"error": "Invalid rater ID"}), 400

        agent = User.query.filter_by(uuid=agent_id).first()
        if not agent or agent.user_type != "AGENT":
            return jsonify({"error": "Invalid agent ID"}), 400

        existing_rating = UserRating.query.filter_by(
            rater_id=rater.id,
            agent_id=agent.id,
        ).first()

        if existing_rating:
            # Update existing rating
            existing_rating.rating = rating
            existing_rating.review = review
            db.session.commit()
            return jsonify({"message": "Rating updated."}), 200

        new_rating = UserRating(
            rater_id=rater.id,
            agent_id=agent.id,
            rating=rating,
            review=review,
        )
        db.session.add(new_rating)
        db.session.commit()
        return jsonify({"details": "New rating added."}), 201

    except Exception as e:
        return jsonify({"error": "Error creating rating record for user."}), 400


@rating_user_routes.get("/agent/<string:uuid>/")
# @is_user_active
def get_all_agent_rating_record(uuid):
    try:
        rating = (
            UserRating.query.join(User, User.id == UserRating.agent_id)
            .filter(User.uuid == str(uuid))
            .order_by(UserRating.created_at.desc())
            .all()
        )

        if not rating:
            return jsonify({"error": "Rating record not found."}), 400

        params = request.args.to_dict() if request.method == "GET" else request.json
        page = int(params.pop(VARIABLES["PAGE"], VARIABLES["DEFAULT_PAGE"]))
        per_page = int(params.pop(VARIABLES["PER_PAGE"], VARIABLES["DEFAULT_PER_PAGE"]))

        result = rating_list_schema.dump(rating)
        paginated_result = paginate_result(result, page, per_page)
        return jsonify(paginated_result), 200

    except Exception as e:
        return jsonify({"error": "Error listing rating record(s)."}), 400


@rating_user_routes.get("/<string:uuid>/")
@is_user_active
def get_rating_record(uuid):
    try:
        rating = UserRating.query.filter_by(uuid=uuid).first()
        if not rating:
            return jsonify({"error": "Rating not found."}), 400

        return (
            jsonify(
                {
                    "details": "Rating record retrieved successfully.",
                    "data": rating_schema.dump(rating),
                }
            ),
            200,
        )

    except Exception as e:
        return jsonify({"error": "Error listing rating record(s)."}), 400


@rating_user_routes.patch("/<string:uuid>/")
@is_user_active
def update_rating(uuid):
    try:
        current_user_id = jwt_validation()
        rating = UserRating.query.filter_by(uuid=uuid, rater_id=current_user_id).first()
        if not rating:
            return jsonify({"Rating not found or you are uauthorized to update."}), 400

        data = request.get_json()
        rating = rating_schema.load(data, instance=rating, partial=True)
        db.session.commit()

        return jsonify({"details": rating_schema.dump(rating)}), 200

    except ValidationError as e:
        return jsonify({"error": "Error validating rating record."}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error updating rating record."}), 400


@rating_user_routes.delete("/<string:uuid>/")
@is_user_active
def delete_rating(uuid):
    try:
        current_user_id = jwt_validation()
        rating = UserRating.query.filter_by(uuid=uuid, rater_id=current_user_id).first()
        if not rating:
            return (
                jsonify(
                    {"error": "Rating not found or you are unauthorized to delete."}
                ),
                400,
            )

        db.session.delete(rating)
        db.session.commit()
        return jsonify({"details": "Rating record deleted successfully."}), 204

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error deleting user rating recod."}), 400


@rating_user_routes.get("/agents-by-rating/")
def get_agents_by_rating():
    """
    Get agents ordered by highest average rating and total rating count.
    """
    try:
        from app.user.models import User, UserRating

        results = (
            db.session.query(
                User.id,
                User.uuid,
                User.first_name,
                User.last_name,
                User.email,
                User.profile_image,
                func.coalesce(func.avg(UserRating.rating), 0).label("average_rating"),
                func.count(UserRating.id).label("total_ratings"),
            )
            .outerjoin(UserRating, User.id == UserRating.agent_id)
            .filter(User.user_type == "AGENT")  # Ensure we only get agents
            .group_by(User.id)
            .order_by(
                func.coalesce(
                    func.avg(UserRating.rating), 0
                ).desc(),  # Highest avg rating first
                func.count(
                    UserRating.id
                ).desc(),  # If avg rating is same, sort by total ratings
            )
            .all()
        )

        data = [
            {
                "uuid": row.uuid,
                "first_name": row.first_name,
                "last_name": row.last_name,
                "email": row.email,
                "image": row.profile_image,
                "average_rating": round(row.average_rating, 2),
                "total_ratings": row.total_ratings,
            }
            for row in results
        ]

        return jsonify({"agents": data}), 200

    except Exception as e:
        return jsonify({"error": "An error occurred while fetching agents."}), 400
