from app.shared import create, update, delete, get_by_uuid, db, query_data
from app.shared.jwt import jwt_validation
from app.user.permissions import is_user_active, is_user_admin
from app.user.user.package_schema import PackageSchema, PackageListSchema
from app.user.models import Package, User
from flask import request, Blueprint, jsonify
from marshmallow import ValidationError
from sqlalchemy.sql import func

# # Create a Blueprint for package related routes
user_packages_routes = Blueprint("user_package", __name__)

# # Route to create a new package
@user_packages_routes.post("/create/")
@is_user_admin
def create_package():
    """
    Endpoint to create a new package.

    Expects a JSON request body containing the package details.
    Requires the user to be authenticated and authorized to create the package.

    Returns:
        JSON response with the created package details if successful,
        or an error message if the request is invalid or unauthorized.
    """
    data = request.get_json()
    user = jwt_validation()
    if not user:
        return jsonify({"error": "User is unauthorized to create this package."}), 401

    # Assign the current user's ID to the package data
    # data["user_id"] = user.id
    try:
        schema = PackageSchema()
        # Validate and deserialize input into package_data
        package_data = schema.load(data)
        # Create the package and return the response
        return create(package_data, Package, schema)

    except ValidationError as e:
        # Handle validation errors
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        # Handle unexpected errors
        return jsonify({"error": "An error occurred while creating record."}), 400


# # Route to list package
@user_packages_routes.get("/list/")
def get_package():
    """
    Endpoint to retrieve the list of packages ordered by price.

    Returns:
        JSON response with the list of packages if successful,
        or an error message if the request fails.
    """
    try:
        # Retrieve the list of packages ordered by price
        packages = Package.query.order_by(Package.price_per_month.asc()).all()
        schema = PackageListSchema(many=True)
        # Return the list of packages
        return jsonify({"details":schema.dump(packages)}), 200
    except Exception as e:
        # Handle unexpected errors
        return jsonify({"error": "Error listing packages.", "message": str(e)}), 400
    
    
# # Route to retrieve specific package
@user_packages_routes.post("/<string:uuid>/")
def get_package_by_uuid(uuid):
    """
    Endpoint to retrieve a specific package by its UUID.

    Args:
        uuid (str): The unique identifier of the package to be retrieved.

    Returns:
        JSON response containing the package details if found,
        or an error message if the package is not found or an exception occurs.
    """
    try:
        data = request.get_json()
        # Retrieve the package using the provided UUID
        package = get_by_uuid(uuid, Package)
        if not package:
            # Return an error message if the package is not found
            return jsonify({"error": "No package found."}), 400

        # Serialize the package object using the PackageListSchema
        schema = PackageListSchema()
        data = schema.dump(package)

        # Return the serialized package data in the response
        return jsonify({"details": data}), 200

    except Exception as e:
        # Log the exception and return an error message
        return jsonify({"error": "Error listing packages.", "message": str(e)}), 400
    

@user_packages_routes.patch('/update/<string:uuid>/')
@is_user_admin
def update_package(uuid):
    """
    Endpoint to update a package using the provided UUID.

    Args:
        uuid (str): The unique identifier of the package to be updated.

    Returns:
        JSON response containing the updated package details if successful,
        or an error message if the package is not found or an exception occurs.
    """
    package = get_by_uuid(uuid, Package)
    if not package:
        return jsonify({"error": "No package found."}), 400

    try:
        # Get the data from the request body
        update_data = request.get_json()
        
        # Validate the data using the PackageSchema
        schema = PackageSchema()
        validated_data = schema.load(update_data, partial=True)
        
        # Update the package using the validated data
        updated_package = update(package, validated_data)

        # Return the updated package in the response
        return jsonify({"details": schema.dump(updated_package)}), 200

    except ValidationError as error:
        # Handle validation errors
        return jsonify({"error": str(error)}), 400
    
    except Exception as error:
        # Handle unexpected errors
        return jsonify({"error": "An error occurred while updating package record.", "message": str(error)}), 400
       

@user_packages_routes.post('/info/')
@is_user_active
def get_package_info():
    """Endpoint to retrieve a user's package information."""
    try:
        user = jwt_validation()
        package = Package.query.filter_by(id=user.package_id).first()
        if not package:
            return jsonify({"error": f"No package found for user {user.uuid}."}), 400

        schema = PackageSchema()
        package_data = schema.dump(package)

        return jsonify({"details": package_data}), 200

    except ValidationError as error:
        return jsonify({"error": str(error)}), 400
    
    except Exception as error:
        return jsonify({"error": "An error occurred while getting package record."}), 400
       
       
# # Route to delete package
@user_packages_routes.delete("/<string:uuid>/")
@is_user_admin
def delete_package(uuid):
    """
    Endpoint to delete a package record using the provided UUID.

    Args:
        uuid (str): The unique identifier of the package to be deleted.

    Returns:
        JSON response containing a success message if successful,
        or an error message if the package is not found or an exception occurs.
    """
    try:
        # Retrieve the package using the provided UUID
        package = get_by_uuid(uuid, Package)
        if not package:
            # Return an error message if the package is not found
            return jsonify({"error": "No package found."}), 400

        # Delete the package
        delete(package)
        # Return a success message if the package is successfully deleted
        return jsonify({"message": "Package successfully deleted."}), 204 

    except Exception as e:
        # Log the exception and return an error message
        return jsonify({"error": "An error occurred while deleting the package.", "message": str(e)}), 400