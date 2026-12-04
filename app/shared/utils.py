import io, boto3, uuid, os, math
from flask import request
from itertools import islice
from botocore.exceptions import NoCredentialsError, ClientError
from werkzeug.utils import secure_filename

def paginate_result(result, page=1, per_page=10):
    """
    Paginate a list of dictionaries.
    
    :param result: The list of dictionaries to paginate.
    :param page: The current page number.
    :param per_page: The number of results per page.
    :return: A paginated list of dictionaries.
    """
     # Ensure page and per_page are valid
    page = max(1, int(page))
    per_page = max(1, int(per_page))

    total_items = len(result)
    total_pages = math.ceil(total_items / per_page)

    start = (page - 1) * per_page
    end = start + per_page
    paginated_result = list(islice(result, start, end))

    return {
        "total_items": total_items,
        "total_pages": total_pages,
        "current_page": page,
        "per_page": per_page,
        "data": paginated_result
    }
    
    
def apply_order_by(query, order_by, model_name, valid_fields):
    if order_by:
        field, direction = order_by.split(':') if ':' in order_by else (order_by, 'asc')
        if field not in valid_fields:
            return 
        
        if direction not in ['asc', 'desc']:
            return 

        if direction == 'desc':
            query = query.order_by(getattr(model_name, field).desc())
        else:
            query = query.order_by(getattr(model_name, field).asc())

    return query


def apply_filter_by(model_name, query, **filter_kwargs):
    """
    Filters the model's records based on the provided filter arguments.
    
    :param model_name: The model class (e.g., User)
    :param filter_kwargs: The filtering criteria as key-value pairs (e.g., username='johndoe')
    :return: Query results filtered based on the provided arguments
    """
    model_columns = {column.name for column in model_name.__table__.columns}

    for key, value in filter_kwargs.items():
        if key in model_columns: 
            # Apply case-insensitive filtering using ilike
            query = query.filter(getattr(model_name, key).ilike(f"%{value}%"))
    
    return query

def check_invalid_fields(model_name, params):
    # Access fields from Marshmallow schema using __dict__ if fields attribute is missing
    valid_fields = [column.name for column in model_name.__table__.columns]
    
    invalid_fields = []
    for key, value in params.items():
        if key not in valid_fields:
            invalid_fields.append(key)
    
    # If there are any invalid fields, return them
    if invalid_fields:
        return {"error": "Invalid fields", "invalid_fields": invalid_fields}

    

class DigitalOceanSpacesService:
    def __init__(self):
        self.access_key = os.environ.get("DO_SPACES_ACCESS_KEY")
        self.secret_key = os.environ.get("DO_SPACES_SECRET_KEY")
        self.region = os.environ.get("DO_SPACES_REGION", "sfo3")
        self.endpoint = f"https://{self.region}.digitaloceanspaces.com"
        self.bucket_name = os.environ.get("DO_SPACES_BUCKET", "jyaswa")
        
        # Initialize the session
        self.session = boto3.session.Session()
        self.client = self.session.client('s3',
                                         region_name=self.region,
                                         endpoint_url=self.endpoint,
                                         aws_access_key_id=self.access_key,
                                         aws_secret_access_key=self.secret_key)
    
    def upload_file(self, file_data, original_filename, content_type, folder="business-listings"):
        """
        Upload a file to Digital Ocean Spaces

        Args:
            file_data: The binary data of the file
            original_filename: Original filename
            content_type: MIME type of the file
            folder: Folder path in the bucket

        Returns:
            Dict with filename, url, size, and content_type information
        """
        try:
            # Generate a unique filename to avoid collisions
            filename = f"{uuid.uuid4()}-{secure_filename(original_filename)}"
            
            # Full path in the DO Spaces
            key = f"{folder}/{filename}"
            
            # Ensure file_data is a BytesIO object, and get its size correctly
            if isinstance(file_data, io.BytesIO):
                file_size = len(file_data.getbuffer())  # Use getbuffer() to get the size of the byte stream
            else:
                file_size = len(file_data)  # In case the file_data is already in bytes
            
            # Upload the file to DigitalOcean Spaces
            self.client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=file_data,
                ContentType=content_type,
                ACL='public-read'  # Make the file publicly accessible
            )
            
            # Generate the URL to the uploaded file
            url = f"https://{self.bucket_name}.{self.region}.digitaloceanspaces.com/{key}"
            
            # Return file details
            return {
                'filename': filename,
                'original_filename': original_filename,
                'url': url,
                'size': file_size, 
                'content_type': content_type
            }

        except NoCredentialsError:
            raise Exception("Digital Ocean Spaces credentials not available")
        except ClientError as e:
            raise Exception(f"Error uploading to Digital Ocean Spaces: {str(e)}")
        except Exception as e:
            raise Exception(f"Unexpected error: {str(e)}")

    def delete_file(self, key):
        """
        Delete a file from Digital Ocean Spaces
        
        Args:
            key: The key (path) of the file in the bucket
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception as e:
            print(f"Error deleting file: {str(e)}")
            return False