import os

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


MAX_FPO_DOCUMENT_SIZE = 10 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
}


def validate_registration_document(uploaded_file):
    extension = os.path.splitext(uploaded_file.name)[1].lower()
    if uploaded_file.size <= 0:
        raise ValidationError("The registration document cannot be empty.")
    if uploaded_file.size > MAX_FPO_DOCUMENT_SIZE:
        raise ValidationError("The registration document must be 10 MB or smaller.")

    if extension == ".pdf":
        uploaded_file.seek(0)
        valid = uploaded_file.read(5) == b"%PDF-"
        uploaded_file.seek(0)
        if not valid:
            raise ValidationError("Upload a valid PDF registration document.")
        return

    expected_format = ALLOWED_IMAGE_FORMATS.get(extension)
    if not expected_format:
        raise ValidationError("Upload a PDF, JPG, JPEG, or PNG document.")

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            actual_format = image.format
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValidationError("Upload a valid PDF, JPG, JPEG, or PNG document.")
    finally:
        uploaded_file.seek(0)

    if actual_format != expected_format:
        raise ValidationError("The document extension does not match its file type.")
