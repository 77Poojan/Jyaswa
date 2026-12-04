import io
from .utils import DigitalOceanSpacesService

spaces_service = DigitalOceanSpacesService()

import io

def upload_to_spaces(image_data, filename, content_type):
    """Upload image data to the spaces service"""
    try:
        # Create a BytesIO object from the image data
        image_bytes = io.BytesIO(image_data)
        file_size = len(image_bytes.getbuffer())

        # Check if the file size is less than or equal to 5MB (5 * 1024 * 1024 bytes)
        if file_size > 5 * 1024 * 1024:
            return None, f"Error uploading image '{filename}': File size exceeds 5MB limit."

        # Log the file size for debugging
        print(f"Uploading {filename} with size {file_size} bytes")

        # Upload the file to the space
        upload_result = spaces_service.upload_file(
            file_data=image_bytes,
            original_filename=filename,
            content_type=content_type,
        )

        if not upload_result:
            return None, f"Error uploading image '{filename}': No result returned from spaces service."

        return upload_result, None
    
    except Exception as e:
        # Log the error and return it
        return None, f"Error uploading image '{filename}': {str(e)}"
