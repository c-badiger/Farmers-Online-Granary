"""Local image measurements for informational visual-quality observations."""

from io import BytesIO, UnsupportedOperation
import warnings

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError


ENGINE = "opencv-visual-indicators-v1"
ASSESSMENT_TYPE = "informational_observations"
ASSESSMENT_RELIABILITY = "limited"

MAX_ENCODED_BYTES = 10 * 1024 * 1024
MAX_IMAGE_DIMENSION = 8192
MAX_IMAGE_PIXELS = 12_000_000
MIN_IMAGE_DIMENSION = 128
MIN_IMAGE_PIXELS = 32_768
ANALYSIS_MAX_DIMENSION = 1024

# These are conservative image-screening thresholds, not produce-quality thresholds.
DARK_LUMINANCE_THRESHOLD = 0.08
BRIGHT_LUMINANCE_THRESHOLD = 0.92
LOW_DETAIL_LAPLACIAN_VARIANCE = 5.0

SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
LIMITATIONS = [
    "Measurements describe image pixels, not product quality.",
    "Lighting, camera settings, background, and packaging affect these values.",
    "This service does not identify defects, contamination, freshness, or internal properties.",
    "No grade, certification, or food-safety conclusion is produced.",
]


def _result(status, indicators=None, warnings_list=None, image_dimensions=None):
    result = {
        "engine": ENGINE,
        "assessment_type": ASSESSMENT_TYPE,
        "assessment_reliability": ASSESSMENT_RELIABILITY,
        "status": status,
        "indicators": indicators or {"measurements": {}, "interpretations": {}},
        "warnings": warnings_list or [],
        "limitations": list(LIMITATIONS),
        "manual_review_required": True,
    }
    if image_dimensions is not None:
        result["image_dimensions"] = {
            "width": int(image_dimensions[0]),
            "height": int(image_dimensions[1]),
        }
    return result


def _manual_review(code, message, image_dimensions=None):
    return _result(
        "manual_review",
        warnings_list=[{"code": code, "message": message}],
        image_dimensions=image_dimensions,
    )


def _read_image_bytes(source):
    if isinstance(source, (bytes, bytearray, memoryview)):
        byte_length = source.nbytes if isinstance(source, memoryview) else len(source)
        if byte_length > MAX_ENCODED_BYTES:
            return None, "image_too_large"
        return bytes(source), None

    read = getattr(source, "read", None)
    if not callable(read):
        return None, "invalid_input"

    position = None
    try:
        position = source.tell()
        source.seek(0)
    except (AttributeError, OSError, UnsupportedOperation):
        position = None

    try:
        data = read(MAX_ENCODED_BYTES + 1)
    finally:
        if position is not None:
            try:
                source.seek(position)
            except (AttributeError, OSError, UnsupportedOperation, ValueError):
                pass

    if not isinstance(data, (bytes, bytearray, memoryview)):
        return None, "invalid_input"
    if len(data) > MAX_ENCODED_BYTES:
        return None, "image_too_large"
    return bytes(data), None


def _dominant_color_description(hsv_image):
    hue = hsv_image[:, :, 0]
    saturation = hsv_image[:, :, 1]
    saturated_hue = hue[saturation >= 32]

    if saturated_hue.size == 0:
        return "low-saturation-or-neutral"

    histogram = np.bincount(saturated_hue.ravel(), minlength=180)
    hue_degrees = int(np.argmax(histogram)) * 2

    if hue_degrees < 15 or hue_degrees >= 345:
        return "red-dominant"
    if hue_degrees < 45:
        return "orange-dominant"
    if hue_degrees < 75:
        return "yellow-dominant"
    if hue_degrees < 165:
        return "green-dominant"
    if hue_degrees < 195:
        return "cyan-dominant"
    if hue_degrees < 255:
        return "blue-dominant"
    if hue_degrees < 285:
        return "purple-dominant"
    return "magenta-dominant"


def analyze_visual_quality(image_source):
    """Measure basic image properties without assessing or grading the product.

    ``image_source`` may be bytes-like data or a readable file object. For
    seekable file objects, the original read position is restored.
    """
    try:
        encoded, input_error = _read_image_bytes(image_source)
    except (OSError, TypeError, ValueError, UnsupportedOperation):
        return _manual_review(
            "unreadable_input",
            "The image data could not be read; manual review is required.",
        )

    if input_error == "image_too_large":
        return _manual_review(
            "encoded_image_too_large",
            "The encoded image exceeds the analysis size limit.",
        )
    if input_error:
        return _manual_review(
            "invalid_input",
            "No readable image data was provided.",
        )
    if not encoded:
        return _manual_review(
            "empty_image",
            "The image contains no data.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(encoded)) as header:
                image_format = header.format
                width, height = header.size
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        UnidentifiedImageError,
        ValueError,
    ):
        return _manual_review(
            "invalid_or_corrupt_image",
            "The image could not be safely identified; manual review is required.",
        )

    if image_format not in SUPPORTED_FORMATS:
        return _manual_review(
            "unsupported_image_format",
            "Only JPEG, PNG, and WebP image data can be analyzed.",
            (width, height),
        )
    if (
        width <= 0
        or height <= 0
        or width > MAX_IMAGE_DIMENSION
        or height > MAX_IMAGE_DIMENSION
        or width * height > MAX_IMAGE_PIXELS
    ):
        return _manual_review(
            "image_dimensions_exceed_limit",
            "Image dimensions exceed the safe analysis limits.",
            (width, height),
        )
    if (
        width < MIN_IMAGE_DIMENSION
        or height < MIN_IMAGE_DIMENSION
        or width * height < MIN_IMAGE_PIXELS
    ):
        return _manual_review(
            "low_resolution",
            "The image is too small for reliable visual measurements.",
            (width, height),
        )

    try:
        encoded_array = np.frombuffer(encoded, dtype=np.uint8)
        decoded = cv2.imdecode(encoded_array, cv2.IMREAD_COLOR)
        if decoded is None:
            return _manual_review(
                "decode_failed",
                "OpenCV could not decode the image; manual review is required.",
                (width, height),
            )

        decoded_height, decoded_width = decoded.shape[:2]
        if (
            decoded_width > MAX_IMAGE_DIMENSION
            or decoded_height > MAX_IMAGE_DIMENSION
            or decoded_width * decoded_height > MAX_IMAGE_PIXELS
        ):
            return _manual_review(
                "decoded_dimensions_exceed_limit",
                "Decoded image dimensions exceed the safe analysis limits.",
                (decoded_width, decoded_height),
            )

        scale = min(
            ANALYSIS_MAX_DIMENSION / max(decoded_width, decoded_height),
            1.0,
        )
        if scale < 1.0:
            analysis_image = cv2.resize(
                decoded,
                (
                    max(1, round(decoded_width * scale)),
                    max(1, round(decoded_height * scale)),
                ),
                interpolation=cv2.INTER_AREA,
            )
        else:
            analysis_image = decoded

        gray = cv2.cvtColor(analysis_image, cv2.COLOR_BGR2GRAY)
        normalized_bgr = analysis_image.astype(np.float32) / 255.0
        mean_luminance = float(np.mean(gray, dtype=np.float64) / 255.0)
        mean_channel_stddev = float(
            np.mean(np.std(normalized_bgr, axis=(0, 1), dtype=np.float64))
        )

        hsv = cv2.cvtColor(analysis_image, cv2.COLOR_BGR2HSV)
        dominant_color = _dominant_color_description(hsv)

        edges = cv2.Canny(gray, 80, 160)
        edge_density = float(np.count_nonzero(edges) / edges.size)
        laplacian = cv2.Laplacian(gray, cv2.CV_32F)
        laplacian_variance = float(np.var(laplacian, dtype=np.float64))
    except (cv2.error, MemoryError, TypeError, ValueError):
        return _manual_review(
            "analysis_failed",
            "Image measurements could not be completed safely.",
            (width, height),
        )

    warnings_list = []
    if mean_luminance <= DARK_LUMINANCE_THRESHOLD:
        warnings_list.append(
            {
                "code": "extreme_darkness",
                "message": "Mean image luminance is very low; lighting may limit inspection.",
            }
        )
    elif mean_luminance >= BRIGHT_LUMINANCE_THRESHOLD:
        warnings_list.append(
            {
                "code": "extreme_brightness",
                "message": "Mean image luminance is very high; exposure may limit inspection.",
            }
        )

    if laplacian_variance < LOW_DETAIL_LAPLACIAN_VARIANCE:
        warnings_list.append(
            {
                "code": "low_detail_or_possible_blur",
                "message": (
                    "The image has little edge detail; this may reflect blur "
                    "or a visually uniform scene."
                ),
            }
        )

    return _result(
        "manual_review" if warnings_list else "analyzed",
        indicators={
            "measurements": {
                "mean_normalized_luminance": round(mean_luminance, 4),
                "mean_rgb_channel_stddev": round(mean_channel_stddev, 4),
                "edge_texture_density": round(edge_density, 4),
                "laplacian_variance": round(laplacian_variance, 4),
            },
            "interpretations": {
                "coarse_dominant_color": dominant_color,
            },
        },
        warnings_list=warnings_list,
        image_dimensions=(width, height),
    )
