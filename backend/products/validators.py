import os

from django.core.exceptions import ValidationError


MAX_QUALITY_IMAGE_SIZE = 10 * 1024 * 1024
QUALITY_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def validate_quality_image(uploaded_file):
    extension = os.path.splitext(uploaded_file.name)[1].lower()
    if extension not in QUALITY_IMAGE_EXTENSIONS:
        raise ValidationError(
            "Upload a JPG, PNG, or WebP image.",
            code="invalid_image_extension",
        )

    if uploaded_file.size <= 0:
        raise ValidationError("The image file is empty.", code="empty_image")

    if uploaded_file.size > MAX_QUALITY_IMAGE_SIZE:
        raise ValidationError(
            "Each quality photograph must be 10 MB or smaller.",
            code="image_too_large",
        )
