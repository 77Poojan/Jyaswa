# # app/shared/__init__.py
from .database import db
from .utils import check_invalid_fields, apply_filter_by, apply_order_by, paginate_result, DigitalOceanSpacesService
from .config import VARIABLES
from .query import query_data
from .crud import create, get_by_id, get_by_uuid, update, delete
from .mail import send_email
from .jwt import jwt_validation
from .image_utils import upload_to_spaces
