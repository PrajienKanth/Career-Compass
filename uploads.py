import os
import uuid
from werkzeug.utils import secure_filename
from flask import current_app
from PIL import Image, UnidentifiedImageError

# Define allowed image extensions
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# Real image formats Pillow must report for an accepted upload
ALLOWED_FORMATS = {'PNG', 'JPEG', 'GIF'}

MAX_IMAGE_PIXELS = 25_000_000


def is_valid_image(file_storage):
    """Check the file CONTENT is a real, reasonably sized image."""

    try:
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as image:
            image.verify()
            if image.format not in ALLOWED_FORMATS:
                return False
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                return False
        return True
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return False
    finally:
        try:
            file_storage.stream.seek(0)
        except Exception:
            pass

def allowed_file(filename):
    """Check if the file extension is allowed."""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_profile_photo(file_storage):
    """
    Save a profile photo to the uploads directory.
    
    Args:
        file_storage: The FileStorage instance from the request.
        
    Returns:
        The filename of the saved file.
    """
    if (
        file_storage
        and allowed_file(file_storage.filename)
        and is_valid_image(file_storage)
    ):
        # Generate a unique filename to prevent conflicts
        original_filename = secure_filename(file_storage.filename)
        _, extension = os.path.splitext(original_filename)
        unique_filename = f"{uuid.uuid4().hex}{extension}"
        
        # Make sure the upload directory exists
        upload_path = os.path.join(current_app.root_path, 'static/uploads')
        os.makedirs(upload_path, exist_ok=True)
        
        # Save the file
        file_path = os.path.join(upload_path, unique_filename)
        file_storage.save(file_path)
        
        return unique_filename
    
    return None