import json
from io import BytesIO
import unittest

from PIL import Image
from PIL import ImageDraw

from products.visual_quality import MAX_ENCODED_BYTES, analyze_visual_quality


def encoded_image(
    size=(256, 256),
    color=(100, 150, 70),
    image_format="PNG",
    patterned=False,
):
    image = Image.new("RGB", size, color=color)
    if patterned:
        draw = ImageDraw.Draw(image)
        for x in range(0, size[0], 16):
            draw.rectangle((x, 0, min(x + 7, size[0] - 1), size[1] - 1), fill=(40, 100, 20))
    output = BytesIO()
    image.save(output, format=image_format)
    return output.getvalue()


class VisualQualityServiceTests(unittest.TestCase):
    def test_valid_synthetic_image_returns_measurements_without_grade(self):
        image = encoded_image(color=(20, 150, 40), patterned=True)

        result = analyze_visual_quality(image)

        self.assertEqual(result["engine"], "opencv-visual-indicators-v1")
        self.assertEqual(
            result["assessment_type"],
            "informational_observations",
        )
        self.assertEqual(result["assessment_reliability"], "limited")
        self.assertEqual(result["status"], "analyzed")
        self.assertTrue(result["manual_review_required"])
        self.assertIn("mean_normalized_luminance", result["indicators"]["measurements"])
        self.assertIn("edge_texture_density", result["indicators"]["measurements"])
        self.assertEqual(
            result["indicators"]["interpretations"]["coarse_dominant_color"],
            "green-dominant",
        )
        self.assertNotIn("grade", result)
        self.assertNotIn("certification", result)

    def test_empty_and_corrupt_data_return_manual_review(self):
        for data in (b"", b"not an image"):
            with self.subTest(data=data):
                result = analyze_visual_quality(data)
                self.assertEqual(result["status"], "manual_review")
                self.assertTrue(result["manual_review_required"])
                self.assertTrue(result["warnings"])

    def test_very_small_image_requests_manual_review(self):
        result = analyze_visual_quality(encoded_image(size=(32, 32)))

        self.assertEqual(result["status"], "manual_review")
        self.assertEqual(result["warnings"][0]["code"], "low_resolution")

    def test_extremely_bright_image_emits_warning(self):
        result = analyze_visual_quality(encoded_image(color=(255, 255, 255)))

        self.assertIn(
            "extreme_brightness",
            [warning["code"] for warning in result["warnings"]],
        )
        self.assertEqual(result["status"], "manual_review")

    def test_extremely_dark_image_emits_warning(self):
        result = analyze_visual_quality(encoded_image(color=(0, 0, 0)))

        self.assertIn(
            "extreme_darkness",
            [warning["code"] for warning in result["warnings"]],
        )
        self.assertEqual(result["status"], "manual_review")

    def test_unsupported_image_format_returns_manual_review(self):
        result = analyze_visual_quality(encoded_image(image_format="BMP"))

        self.assertEqual(result["status"], "manual_review")
        self.assertEqual(
            result["warnings"][0]["code"],
            "unsupported_image_format",
        )

    def test_image_dimension_limit_is_checked_before_opencv_decode(self):
        result = analyze_visual_quality(encoded_image(size=(8193, 1)))

        self.assertEqual(result["status"], "manual_review")
        self.assertEqual(
            result["warnings"][0]["code"],
            "image_dimensions_exceed_limit",
        )

    def test_invalid_input_type_falls_back_without_raising(self):
        result = analyze_visual_quality(None)

        self.assertEqual(result["status"], "manual_review")
        self.assertEqual(result["warnings"][0]["code"], "invalid_input")

    def test_multibyte_memoryview_respects_encoded_size_limit(self):
        source = memoryview(b"\0" * (MAX_ENCODED_BYTES + 4)).cast("I")

        result = analyze_visual_quality(source)

        self.assertEqual(result["status"], "manual_review")
        self.assertEqual(result["warnings"][0]["code"], "encoded_image_too_large")

    def test_output_is_json_serializable(self):
        result = analyze_visual_quality(encoded_image())

        serialized = json.dumps(result)

        self.assertIsInstance(serialized, str)

    def test_readable_file_bytes_and_position_are_preserved(self):
        original = encoded_image()
        source = BytesIO(original)
        source.seek(7)
        original_position = source.tell()

        analyze_visual_quality(source)

        self.assertEqual(source.getvalue(), original)
        self.assertEqual(source.tell(), original_position)


if __name__ == "__main__":
    unittest.main()
