import os

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError


MAX_PROFILE_PICTURE_SIZE = 5 * 1024 * 1024
MAX_VERIFICATION_DOCUMENT_SIZE = 10 * 1024 * 1024
ALLOWED_PROFILE_PICTURE_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
}
ALLOWED_VERIFICATION_IMAGE_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
}


def validate_profile_picture(uploaded_file):
    if uploaded_file.size <= 0:
        raise ValidationError("The profile picture cannot be empty.")
    if uploaded_file.size > MAX_PROFILE_PICTURE_SIZE:
        raise ValidationError("The profile picture must be 5 MB or smaller.")

    extension = os.path.splitext(uploaded_file.name)[1].lower()
    expected_format = ALLOWED_PROFILE_PICTURE_FORMATS.get(extension)
    if expected_format is None:
        raise ValidationError("Upload a JPG, PNG, or WEBP profile picture.")

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            actual_format = image.format
            image.verify()
    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ):
        raise ValidationError("Upload a valid JPG, PNG, or WEBP image.")
    finally:
        uploaded_file.seek(0)

    if actual_format != expected_format:
        raise ValidationError("The image file type does not match its extension.")


def validate_verification_document(uploaded_file):
    if uploaded_file.size <= 0:
        raise ValidationError("The verification document cannot be empty.")
    if uploaded_file.size > MAX_VERIFICATION_DOCUMENT_SIZE:
        raise ValidationError(
            "The verification document must be 10 MB or smaller."
        )

    extension = os.path.splitext(uploaded_file.name)[1].lower()
    if extension == ".pdf":
        uploaded_file.seek(0)
        signature = uploaded_file.read(5)
        uploaded_file.seek(0)
        if signature != b"%PDF-":
            raise ValidationError("Upload a valid PDF document.")
        return

    expected_format = ALLOWED_VERIFICATION_IMAGE_FORMATS.get(extension)
    if expected_format is None:
        raise ValidationError(
            "Upload a PDF, JPG, PNG, or WEBP verification document."
        )

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            actual_format = image.format
            image.verify()
    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ):
        raise ValidationError(
            "Upload a valid PDF, JPG, PNG, or WEBP verification document."
        )
    finally:
        uploaded_file.seek(0)

    if actual_format != expected_format:
        raise ValidationError("The file type does not match its extension.")
