import logging
import uuid as uuid_module

from flask import Blueprint, jsonify, request
from marshmallow import ValidationError
from sqlalchemy.orm import selectinload

from app.business_listing import (
    BusinessListingCategorySchema,
    BusinessListingCreateCategorySchema,
    Category,
)
from app.shared import db, get_by_uuid, delete
from app.user.permissions import is_user_admin

business_categories_routes = Blueprint("business_listing_categories", __name__)
logger = logging.getLogger(__name__)


def _get_parent_categories(include_subcategories=False):
    query = Category.query.filter(Category.parent_id.is_(None))
    if include_subcategories:
        query = query.options(selectinload(Category.subcategories))
    return query.all()


@business_categories_routes.post("/create/")
@is_user_admin
def create_category_with_subcategories():
    """Create a new category with optional subcategories.

    This route allows the creation of a new category with optional subcategories. It validates
    the input data, checks for the existence of category names, and ensures no duplicate names
    are used within the subcategories.

    Returns:
        JSON response with the created category and subcategories details or an error message.
    """
    try:
        validated_data = BusinessListingCreateCategorySchema().load(
            request.get_json()
        )
        category_name = validated_data["name"]
        subcategory_names = validated_data.get("subcategories", [])

        if len(set(subcategory_names)) != len(subcategory_names):
            return jsonify({"error": "Subcategory with this name already exists"}), 400

        if category_name in subcategory_names:
            return jsonify(
                {
                    "error": (
                        "Subcategory cannot have same name as parent category "
                        f"'{category_name}'"
                    )
                }
            ), 400

        existing_names = {
            category.name
            for category in Category.query.filter(
                Category.name.in_([category_name, *subcategory_names])
            ).all()
        }
        if category_name in existing_names:
            return jsonify(
                {"error": f"Category with name '{category_name}' already exists"}
            ), 400

        duplicate_subcategory = next(
            (name for name in subcategory_names if name in existing_names), None
        )
        if duplicate_subcategory:
            return jsonify(
                {
                    "error": (
                        f"Subcategory with name '{duplicate_subcategory}' "
                        "already exists"
                    )
                }
            ), 400

        new_category = Category(
            name=category_name,
            uuid=str(uuid_module.uuid4()),
        )
        db.session.add(new_category)

        created_subcategories = []
        if subcategory_names:
            db.session.flush()
            for subcategory_name in subcategory_names:
                subcategory = Category(
                    name=subcategory_name,
                    parent_id=new_category.id,
                    uuid=str(uuid_module.uuid4())
                )
                db.session.add(subcategory)
                created_subcategories.append(subcategory)

        db.session.commit()

        response = {
            "category": {
                "name": new_category.name,
                "uuid": new_category.uuid
            }
        }

        if created_subcategories:
            response["subcategories"] = [
                {"name": sub.name, "uuid": sub.uuid}
                for sub in created_subcategories
            ]

        return jsonify(response), 201

    except ValidationError as ve:
        db.session.rollback()
        return jsonify({"error": str(ve)}), 400
    except Exception:
        logger.exception("Failed to create business category")
        db.session.rollback()
        return jsonify({"error": "Error creating category record(s)."}), 400
    

# # Route to list Category with subcategory
@business_categories_routes.get("/")
def get_categories_with_subcategories():
    """
    Get all categories with their subcategories.

    This route returns a list of categories with their respective subcategories.
    """
    try:
        categories = _get_parent_categories(include_subcategories=True)
        # Use the schema to dump the categories with their subcategories
        category_schema = BusinessListingCategorySchema(many=True)
        return jsonify({"details": category_schema.dump(categories)}), 200

    except Exception:
        logger.exception("Failed to fetch business categories with subcategories")
        return jsonify({"error": "An error occurred while fetching categories."}), 400
  
    
# # Route to list Category only
@business_categories_routes.get('/categories/')
def business_categories():
    """
    Get all categories without subcategories.

    This route returns a list of categories without their subcategories.
    """
    try:
        categories = _get_parent_categories()
        # Use the schema to dump the categories without subcategories
        schema = BusinessListingCategorySchema(exclude=("subcategories",), many=True)
        # Dump the categories to JSON
        result = schema.dump(categories)
        # Return the JSON response
        return jsonify({"details": result}), 200

    except Exception:
        logger.exception("Failed to fetch business categories")
        return jsonify({"error": "Error fetching business categories."}), 400

    
# # Route to get a Category by uuid, including subcategories
@business_categories_routes.get("/<string:uuid>/")
def get_category(uuid):
    """
    Get a category and its subcategories by UUID.

    This route returns a category and its subcategories by UUID.
    """
    try:
        # Retrieve the category by UUID
        category = get_by_uuid(uuid, Category)
        if not category:
            # Return an error if the category is not found
            return jsonify({"error": "Category not found."}), 400

        subcategories = [
            {
                "name": subcat.name,
                "uuid": subcat.uuid
            } for subcat in category.subcategories
        ]

        # Return the JSON response
        return jsonify({
            "details": {
                "category": {
                    "name": category.name,
                    "uuid": category.uuid,
                    "category_image": category.category_image
                },
                "subcategories": subcategories
            }
        }), 200

    except Exception:
        logger.exception("Failed to retrieve business category %s", uuid)
        return jsonify({
            "error": "An error occurred while retrieving the category."
        }), 400
    
    
# # Route to update a Category by uuid, including updating subcategories
@business_categories_routes.patch("/update/<string:uuid>/")
@is_user_admin
def update_category(uuid):
    """
    Update a category and its subcategories.

    This route updates a category and its subcategories.
    """
    try:
        # Get the category by UUID
        category = get_by_uuid(uuid, Category)
        if not category:
            return jsonify({"error": "Category not found"}), 404

        validated_data = BusinessListingCreateCategorySchema().load(
            request.get_json(),
            partial=True,
        )
        new_name = validated_data.get("name", category.name)

        if "name" in validated_data:
            if new_name == category.name:
                return jsonify({"error": "New name is same as current name"}), 400

            existing_category = Category.query.filter(
                Category.name == new_name,
                Category.id != category.id,
            ).first()
            if existing_category:
                category_type = (
                    "parent category"
                    if existing_category.parent_id is None
                    else "subcategory"
                )
                return jsonify(
                    {
                        "error": (
                            f"Category with name '{new_name}' already exists "
                            f"as {category_type}"
                        )
                    }
                ), 400

        if "subcategories" in validated_data:
            subcategory_names = validated_data["subcategories"]
            existing_subcategories = {
                subcategory.name for subcategory in category.subcategories
            }

            counts = {}
            for name in subcategory_names:
                counts[name] = counts.get(name, 0) + 1
            duplicate_names = [
                name for name in subcategory_names if counts[name] > 1
            ]
            if duplicate_names:
                return jsonify(
                    {
                        "error": (
                            "Duplicate subcategory names in request: "
                            f"{', '.join(duplicate_names)}"
                        )
                    }
                ), 400

            if new_name in subcategory_names:
                return jsonify(
                    {
                        "error": (
                            "Subcategory cannot have same name as parent category "
                            f"'{new_name}'"
                        )
                    }
                ), 400

            new_subcategory_names = (
                set(subcategory_names) - existing_subcategories
            )
            conflicting_names = set()
            if new_subcategory_names:
                conflicting_names = {
                    existing.name
                    for existing in Category.query.filter(
                        Category.name.in_(new_subcategory_names),
                        Category.id != category.id,
                    ).all()
                }

            conflicting_name = next(
                (
                    name
                    for name in subcategory_names
                    if name in conflicting_names
                ),
                None,
            )
            if conflicting_name:
                return jsonify(
                    {
                        "error": (
                            f"Subcategory with name '{conflicting_name}' "
                            "already exists"
                        )
                    }
                ), 400

        if "name" in validated_data:
            category.name = new_name

        if "subcategories" in validated_data:
            for subcategory_name in subcategory_names:
                if subcategory_name not in existing_subcategories:
                    category.subcategories.append(
                        Category(
                            name=subcategory_name,
                            uuid=str(uuid_module.uuid4()),
                        )
                    )

        db.session.commit()

        return jsonify(
            {
                "details": {
                    "category": {"name": category.name, "uuid": category.uuid},
                    "subcategories": [
                        {"name": sub.name, "uuid": sub.uuid}
                        for sub in category.subcategories
                    ],
                }
            }
        ), 200

    except ValidationError as ve:
        db.session.rollback()
        return jsonify({"error": str(ve)}), 400
    except Exception:
        logger.exception("Failed to update business category %s", uuid)
        db.session.rollback()
        return jsonify({"error": "Error updating category"}), 400
       

# # Route to delete a Category by uuid
@business_categories_routes.delete("/delete/<string:category_uuid>/")
@is_user_admin
def delete_category(category_uuid):
    """
    Delete a category by uuid.

    This route deletes a category by uuid. It first checks if the category exists and
    if it has subcategories. If the category has subcategories, it is not deleted and
    an error is returned. Otherwise, the category is deleted and a success message is returned.

    Parameters:
        category_uuid (str): UUID of the category to be deleted.

    Returns:
        JSON response with either an error message or a success message.
    """
    category = get_by_uuid(category_uuid, Category)
    if not category:
        return jsonify({"error": "Category not found."}), 400

    if category.subcategories:
        return jsonify({"error": "Category has subcategories and cannot be deleted."}), 400

    delete(category)
    return jsonify({"details": "Category deleted successfully."}), 204


# # Route to get category (only parent) and business_listing
@business_categories_routes.get("/total-business-listing/")
def get_category_business_listing_count():
    try:
        category_list = Category.get_categories_with_parent_and_listing_count()
        return jsonify({"details": category_list}), 200
    
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    
    
# # Route to get category, sub_category and business_listing count
@business_categories_routes.get("/subcategory/total-business-listing/")
def get_each_category_subcategory_business_listing_count():
    """
    Get business listings count for each category and its subcategories.

    This route returns a list of categories with their respective subcategories and
    business listing counts. The list is sorted in descending order by business listing
    count.

    Returns:
        JSON response with a list of categories with their respective subcategories and
        business listing counts.
    """
    try:
        # Get all categories with their subcategories and business listing counts
        categories_with_subcategories_and_listing_counts = (
            Category.get_categories_with_subcategories_and_listing_count()
        )
        
        # Return the result
        return jsonify({"details": categories_with_subcategories_and_listing_counts}), 200
    
    except Exception as e:
        # Return an error if an exception occurs
        return jsonify({"error": "An error occurred while fetching category records."}), 400
    

# # Route to get category, sub_category and business listing details
@business_categories_routes.get("/business-listing/")
def get_business_listings_by_category():
    """
    Get business listings details for all categories and subcategories.

    This route returns a list of categories with their respective subcategories and
    business listing details. The list is sorted in descending order by business listing
    count.

    Returns:
        JSON response with a list of categories with their respective subcategories and
        business listing details.
    """
    try:
        # Get all categories with their subcategories and business listing details
        category_listings = Category.get_business_listings_details_with_root_categories()
        
        # Return the result
        return jsonify({"details": category_listings}), 200
    
    except Exception as e:
        return jsonify({"error": "An error occurred while fetching category records."}), 400