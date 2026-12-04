from functools import wraps
from flask import g, jsonify

from functools import wraps
from flask import jsonify
from app.shared.jwt import jwt_validation


def is_user_role(required_role=None):
    """
    Decorator to check if the user is active and has a specific role after JWT validation.

    Args:
        required_role (list): List of roles that the user must have to access the resource.

    Returns:
        function: Decorator function
    """

    def decorator(view_function):
        """
        Decorator function to check if the user is active and has a specific role after JWT validation.
        """

        @wraps(view_function)
        def wrapper(*args, **kwargs):
            """
            Check if the user is active and has a specific role.
            """
            try:
                # Validate the user with JWT
                user = jwt_validation()

            except Exception as e:
                return (
                    jsonify({"error": f"Access denied. Invalid or expired token."}),
                    403,
                )

            try:
                if user and isinstance(user, dict) and "error" in user:
                    return jsonify(user), 401

                # Check if user is not found or token is invalid
                if not user:
                    return jsonify({"error": "User not found or invalid token."}), 401

                # Check if user is blocked
                if user.is_blocked:
                    return jsonify({"error": "User is blocked."}), 401

                # Check if user account is inactive
                if not user.is_active:
                    return (
                        jsonify(
                            {
                                "error": "User account is inactive. Please contact support."
                            }
                        ),
                        401,
                    )

                # Check if user is not verified
                if not user.user_verified:
                    return jsonify({"error": "User is not verified."}), 401

                # Role-based access control
                if required_role and user.user_type.lower() not in required_role:
                    return (
                        jsonify(
                            {"error": f"Access denied. Requires {required_role} role."}
                        ),
                        403,
                    )

                # If everything checks out, call the original view function
                return view_function(*args, **kwargs)

            except Exception as e:
                return (
                    jsonify({"error": "Error validating user or processing data."}),
                    400,
                )

        return wrapper

    return decorator


is_user_active = is_user_role(["admin", "user", "agent"])
is_user_user = is_user_role(["user"])
is_user_agent = is_user_role(["agent"])
is_user_admin = is_user_role(["admin"])
is_user_admin_user = is_user_role(["admin", "user"])
is_user_admin_seller_agent = is_user_role(["admin", "user", "agent"])
is_user_user_agent = is_user_role(["user", "agent"])
