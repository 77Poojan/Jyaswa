import logging
from datetime import datetime, timedelta

from firebase_admin.exceptions import FirebaseError
from flask import jsonify
from google.api_core.exceptions import GoogleAPICallError
from sqlalchemy.exc import SQLAlchemyError

from app.business_listing.models import BusinessListing
from app.fcm.firebase import get_firestore_client
from app.user.models import User

logger = logging.getLogger(__name__)


def get_this_week_dates():
    # Get today's date
    today = datetime.now()

    # Get the start of the week (Sunday)
    start_of_week = today - timedelta(days=today.weekday() + 1)

    # Generate a list of weekday names for this week (Sunday to Saturday)
    week_dates = [
        (start_of_week + timedelta(days=i)).strftime("%A") for i in range(7)
    ]  # '%A' gives weekday name
    return week_dates


def get_daily_views_report(user_id: int):
    try:
        # Assuming user_id is the UUID of the user, so we'll use it to query the User model
        user = User.query.filter_by(uuid=user_id).first()

        if user:
            # Get the business listings associated with the user
            business_listings = BusinessListing.query.filter_by(user_id=user.id).all()
            # Create a set of business IDs for quick lookup
            user_business_ids = [business.uuid for business in business_listings]
        else:
            return jsonify({"error": "User not found."}), 400

        fdb_business = get_firestore_client()
        business_collection = fdb_business.collection("business_view_counts")

        # Get the previous 7 days
        today = datetime.now()
        last_7_days = [(today - timedelta(days=i)) for i in range(7)]

        # Get the names of the days for the previous 7 days (e.g., 'Sunday', 'Monday', etc.)
        week_dates = [
            last_7_days[i].strftime("%A").lower() for i in range(7)
        ]  # ['sunday', 'monday', ...]

        # Initialize the daily view counts (0 views initially for each day)
        daily_view_counts = {day: 0 for day in week_dates}

        # Iterate through all business documents in the business_view_counts collection
        for business_doc in business_collection.stream():
            business_id = business_doc.id
            # Only process the business if it belongs to the user
            if business_id not in user_business_ids:
                continue

            business_data = business_doc.to_dict()
            # Iterate through each of the previous 7 days
            for i, day_name in enumerate(week_dates):
                day_date = last_7_days[i].strftime("%Y-%m-%d")

                if day_date in business_data:
                    unique_user_ids = set(business_data[day_date])
                    daily_view_counts[day_name] += len(unique_user_ids)

        # Return the view counts for each day of the week
        return jsonify(daily_view_counts), 200

    except (FirebaseError, GoogleAPICallError, SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to retrieve daily business views")
        return jsonify({"error": "Error listing business views."}), 400


def get_weekly_views_report(user_id: int):
    try:
        # Get user by UUID
        user = User.query.filter_by(uuid=user_id).first()
        if not user:
            return jsonify({"error": "User not found."}), 400

        # Get user's business listings
        business_listings = BusinessListing.query.filter_by(user_id=user.id).all()
        user_business_ids = {
            business.uuid for business in business_listings
        }  # Use set for faster lookup

        fdb_business = get_firestore_client()
        business_collection = fdb_business.collection("business_view_counts")

        # Prepare 4 week buckets
        today = datetime.now()
        weekly_view_counts = {"week_1": 0, "week_2": 0, "week_3": 0, "week_4": 0}

        # Generate mapping of date to week label
        date_to_week = {}
        for i in range(28):
            date = today - timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")
            if i < 7:
                date_to_week[date_str] = "week_1"
            elif i < 14:
                date_to_week[date_str] = "week_2"
            elif i < 21:
                date_to_week[date_str] = "week_3"
            else:
                date_to_week[date_str] = "week_4"

        # Process business view counts
        for business_doc in business_collection.stream():
            if business_doc.id not in user_business_ids:
                continue

            business_data = business_doc.to_dict()
            for date_str, week_label in date_to_week.items():
                if date_str in business_data:
                    unique_user_ids = set(business_data[date_str])
                    weekly_view_counts[week_label] += len(unique_user_ids)

        return jsonify(weekly_view_counts), 200

    except (FirebaseError, GoogleAPICallError, SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to retrieve weekly business views")
        return jsonify({"error": "Error listing business views."}), 400


def get_monthly_views_report(user_id: int):
    try:
        user = User.query.filter_by(uuid=user_id).first()
        if not user:
            return jsonify({"error": "User not found."}), 400

        business_listings = BusinessListing.query.filter_by(user_id=user.id).all()
        user_business_ids = {business.uuid for business in business_listings}

        fdb_business = get_firestore_client()
        business_collection = fdb_business.collection("business_view_counts")

        # Set start and end dates for the current year
        now = datetime.now()
        start_of_year = datetime(now.year, 1, 1)
        end_of_year = datetime(now.year, 12, 31)

        # Initialize monthly view count dict with all 12 months set to 0
        month_names = [
            datetime(now.year, m, 1).strftime("%B").lower() for m in range(1, 13)
        ]
        monthly_view_counts = {month: 0 for month in month_names}

        # Map each date of the year to its month
        date_to_month = {}
        days_in_year = (end_of_year - start_of_year).days + 1
        for i in range(days_in_year):
            date = start_of_year + timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")
            month_name = date.strftime("%B").lower()
            date_to_month[date_str] = month_name

        # Process Firestore business view counts
        for business_doc in business_collection.stream():
            if business_doc.id not in user_business_ids:
                continue

            business_data = business_doc.to_dict()
            for date_str, month_name in date_to_month.items():
                if date_str in business_data:
                    unique_user_ids = set(business_data[date_str])
                    monthly_view_counts[month_name] += len(unique_user_ids)

        return jsonify(monthly_view_counts), 200

    except (FirebaseError, GoogleAPICallError, SQLAlchemyError, TypeError, ValueError):
        logger.exception("Failed to retrieve monthly business views")
        return jsonify({"error": "Error listing business views."}), 400
