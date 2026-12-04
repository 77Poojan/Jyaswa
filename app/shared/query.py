import logging
from app.shared import apply_filter_by, apply_order_by, check_invalid_fields, paginate_result, VARIABLES
from flask import request
from sqlalchemy import or_, func

logger = logging.getLogger(__name__)

def query_data(model_name, model_schema, page, per_page, order_by, search_query, extra_query=False, parameters=None, search_fields=None):
    try:
        if parameters is None:
            params = request.args.to_dict() if request.method == "GET" else request.json
        else:
            params = parameters
        
        if params: 
            # Check if fields are valid model fields  
            if check_invalid_fields(model_name, params):
                return check_invalid_fields(model_name, params)

        # Start with a base query (all records)
        filtered_data = model_name.query

        # Separate parameters into boolean, list, and other key-value pairs
        boolean_values, list_values, other_values = _sort_params(params)

        if boolean_values:
            # Apply filters based on boolean values (e.g., `is_active=True`)
            filtered_data = _apply_boolean_filters(filtered_data, boolean_values, model_name)

        if list_values:
            # Apply filters based on list values (e.g., `sub_categories=electronics,furniture`)
            filtered_data = _apply_list_filters(filtered_data, list_values, model_name)

        if other_values:
            # Apply other key-value filters
            filtered_data = apply_filter_by(model_name, filtered_data, **other_values)

        # Apply search filters if search_query is provided
        if search_query and search_fields:
            filtered_data = _apply_search_query(filtered_data, search_query, search_fields, model_name)
    
        # If extra_query is provided, return the filtered data for further processing
        if extra_query:
            return filtered_data
        
        # Apply ordering if order_by is provided
        if order_by:
            filtered_data = _apply_order_by(filtered_data, order_by, model_name)


        # Execute the query to fetch all results
        obj = filtered_data.all()

        # Serialize the result using the provided schema
        schema = model_schema(many=True)
        result = schema.dump(obj, many=True)

        # Paginate the result
        paginated_result = paginate_result(result, page, per_page)

        # Return the paginated response
        return paginated_result
    
    except Exception as e:
        print(e)
        logger.error(f"Error processing the request: {str(e)}")
        return {"error": f"Error processing the request: {str(e)}"}, 400


def _sort_params(params):
    """
    Sort the query parameters into booleans, lists, and key-value pairs.
    """
    boolean_values = []
    list_values = []
    other_values = {}
    if params:
        for key, value in params.items():
            if value.lower() == "true" or value.lower() == "false":
                # Handle booleans
                boolean_values.append((key, value.lower() == "true"))
            elif ',' in value:
                # Handle list values
                list_values.append((key, value.split(',')))
            else:
                # Handle regular key-value pairs
                other_values[key] = value

    return boolean_values, list_values, other_values


def _apply_boolean_filters(query, boolean_values, model_name):
    """
    Apply boolean filters to the query (e.g., `is_active=True`).
    """
    for key, value in boolean_values:
        query = query.filter(getattr(model_name, key) == value)
    return query


def _apply_list_filters(query, list_values, model_name):
    """
    Apply list filters to the query (e.g., `sub_categories=electronics,furniture`).
    This will ensure case-insensitive filtering using `ilike()`.
    """
    for key, value in list_values:
        value_lower = [v.lower() if isinstance(v, str) else v for v in value]
        filters = [getattr(model_name, key).ilike(f"%{v}%") for v in value_lower]
        query = query.filter(or_(*filters))
    return query


def _apply_order_by(query, order_by, model_name):
    """
    Apply ordering to the query based on the `order_by` parameter.
    """
    try:
        return apply_order_by(query, order_by, model_name, ["created_at"])
    except Exception as e:
        logger.warning(f"Error applying order_by: {str(e)}")
        return query


def _apply_search_query(query, search_query, search_fields, model_name):
    """
    Apply search filters to the query based on the `search_query` and `search_fields`.
    This will ensure case-insensitive search.
    """
    try:
        filter_conditions = [] 
        search_query = search_query.lower()

        for field in search_fields:
            field_attr = getattr(model_name, field, None)
            if field_attr:
                filter_conditions.append(field_attr.ilike(f"%{search_query}%"))
        return query.filter(or_(*filter_conditions))

    except Exception as e:
        logger.error(f"Error applying search query: {str(e)}")
        raise  # Re-raise the error after logging it