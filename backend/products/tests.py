from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework.fields import ImageField
from rest_framework.test import APIClient

from accounts.models import UserProfile
from products.models import Product, QualityReport, QualityReview
from products.validators import MAX_QUALITY_IMAGE_SIZE, validate_quality_image


class QualityImageValidatorTests(SimpleTestCase):
    def test_accepts_supported_image_extensions_case_insensitively(self):
        for filename in ("harvest.jpg", "harvest.JPEG", "harvest.png", "harvest.webp"):
            with self.subTest(filename=filename):
                image = SimpleUploadedFile(filename, b"image-bytes")
                validate_quality_image(image)

    def test_rejects_unsupported_extensions(self):
        image = SimpleUploadedFile("harvest.gif", b"image-bytes")

        with self.assertRaises(ValidationError):
            validate_quality_image(image)

    def test_rejects_empty_images(self):
        image = SimpleUploadedFile("harvest.jpg", b"")

        with self.assertRaises(ValidationError):
            validate_quality_image(image)

    def test_rejects_images_over_size_limit(self):
        image = SimpleUploadedFile(
            "harvest.jpg",
            b"x" * (MAX_QUALITY_IMAGE_SIZE + 1),
        )

        with self.assertRaises(ValidationError):
            validate_quality_image(image)

    def test_image_field_rejects_non_image_content(self):
        image = SimpleUploadedFile("harvest.jpg", b"not an image")

        with self.assertRaises(ValidationError):
            ImageField().run_validation(image)


class QualityReportModelTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.farmer_user = user_model.objects.create_user(
            username="farmer",
            password="test-password",
        )
        self.farmer = UserProfile.objects.create(
            user=self.farmer_user,
            role="farmer",
            mobile="1111111111",
        )
        self.other_user = user_model.objects.create_user(
            username="other-farmer",
            password="test-password",
        )
        self.other_farmer = UserProfile.objects.create(
            user=self.other_user,
            role="farmer",
            mobile="2222222222",
        )
        self.reviewer = get_user_model().objects.create_user(
            username="reviewer",
            password="test-password",
            is_staff=True,
        )
        self.product = Product.objects.create(
            seller=self.farmer,
            name="Ragi",
            category="millets",
            price="20.00",
            quantity="5.00",
        )

    def test_report_rejects_a_product_owned_by_another_farmer(self):
        other_product = Product.objects.create(
            seller=self.other_farmer,
            name="Wheat",
            category="cereals",
            price="25.00",
            quantity="4.00",
        )
        report = QualityReport(
            product=other_product,
            product_name=other_product.name,
            farmer=self.farmer,
            farmer_grade=QualityReport.Grade.A,
            harvest_date="2026-01-01",
            variety="Local",
            storage_method="Dry storage",
            packaging_information="Sealed bag",
        )

        with self.assertRaises(ValidationError) as error:
            report.full_clean()

        self.assertIn("product", error.exception.message_dict)

    def test_quality_review_history_cannot_be_updated_or_deleted(self):
        report = QualityReport.objects.create(
            product=self.product,
            product_name=self.product.name,
            farmer=self.farmer,
            farmer_grade=QualityReport.Grade.B,
            harvest_date="2026-01-01",
            variety="Local",
            storage_method="Dry storage",
            packaging_information="Sealed bag",
        )
        review = QualityReview.objects.create(
            report=report,
            reviewer=self.reviewer,
            action=QualityReview.Action.REINSPECTION_REQUESTED,
            remarks="Please provide a clearer photograph.",
        )

        review.remarks = "Changed remarks"
        with self.assertRaises(ValidationError):
            review.save()

        with self.assertRaises(ValidationError):
            review.delete()

    def test_quality_review_rejects_non_staff_reviewer(self):
        report = QualityReport.objects.create(
            product=self.product,
            product_name=self.product.name,
            farmer=self.farmer,
            farmer_grade=QualityReport.Grade.B,
            harvest_date="2026-01-01",
            variety="Local",
            storage_method="Dry storage",
            packaging_information="Sealed bag",
        )

        with self.assertRaises(ValidationError):
            QualityReview.objects.create(
                report=report,
                reviewer=self.farmer_user,
                action=QualityReview.Action.APPROVED,
            )

    def test_product_deletion_preserves_quality_report_snapshot(self):
        report = QualityReport.objects.create(
            product=self.product,
            product_name=self.product.name,
            farmer=self.farmer,
            farmer_grade=QualityReport.Grade.C,
            harvest_date="2026-01-01",
            variety="Local",
            storage_method="Dry storage",
            packaging_information="Sealed bag",
        )

        self.product.delete()
        report.refresh_from_db()

        self.assertIsNone(report.product)
        self.assertEqual(report.product_name, "Ragi")
        self.assertFalse(report.is_verified)


class QualityReportAPITests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.storage_settings = override_settings(
            STORAGES={
                "default": {
                    "BACKEND": "django.core.files.storage.InMemoryStorage",
                    "OPTIONS": {"base_url": "/media/"},
                },
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
                },
            }
        )
        cls.storage_settings.enable()

    @classmethod
    def tearDownClass(cls):
        cls.storage_settings.disable()
        super().tearDownClass()

    def setUp(self):
        user_model = get_user_model()
        self.farmer_user = user_model.objects.create_user(
            username="api-farmer",
            password="test-password",
        )
        self.farmer = UserProfile.objects.create(
            user=self.farmer_user,
            role="farmer",
            mobile="3333333333",
        )
        self.other_farmer_user = user_model.objects.create_user(
            username="api-other-farmer",
            password="test-password",
        )
        self.other_farmer = UserProfile.objects.create(
            user=self.other_farmer_user,
            role="farmer",
            mobile="4444444444",
        )
        self.customer_user = user_model.objects.create_user(
            username="api-customer",
            password="test-password",
        )
        UserProfile.objects.create(
            user=self.customer_user,
            role="customer",
            mobile="5555555555",
        )
        self.staff_user = user_model.objects.create_user(
            username="api-staff",
            password="test-password",
            is_staff=True,
        )
        self.product = self.create_product(self.farmer)
        self.other_product = self.create_product(self.other_farmer, "Wheat")
        self.client = APIClient()

    def create_product(self, farmer, name="Ragi"):
        return Product.objects.create(
            seller=farmer,
            name=name,
            category="millets" if name == "Ragi" else "cereals",
            price="20.00",
            quantity="5.00",
        )

    def make_photo(self, filename="harvest.png"):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), color=(40, 120, 40)).save(buffer, format="PNG")
        return SimpleUploadedFile(
            filename,
            buffer.getvalue(),
            content_type="image/png",
        )

    def make_report_payload(self, product=None, photo_count=2, **overrides):
        payload = {
            "product": str((product or self.product).pk),
            "farmer_grade": "B",
            "harvest_date": "2026-11-01",
            "variety": "Local",
            "storage_method": "Dry storage",
            "cleaning_status": "cleaned",
            "packaging_information": "Sealed food-grade bag",
            "moisture_percentage": "12.50",
            "description": "Harvested this season.",
            "photos": [self.make_photo(f"harvest-{i}.png") for i in range(photo_count)],
        }
        payload.update(overrides)
        return payload

    def create_report(self, product=None):
        self.client.force_authenticate(self.farmer_user)
        response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(product=product),
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return QualityReport.objects.get(pk=response.data["id"])

    def review(self, report, action, user=None):
        self.client.force_authenticate(user or self.staff_user)
        return self.client.post(
            reverse("admin-quality-report-review", kwargs={"pk": report.pk}),
            {"action": action, "remarks": f"Review: {action}."},
            format="json",
        )

    def get_image_status(self, url):
        response = self.client.get(url)
        status_code = response.status_code
        file_to_stream = getattr(response, "file_to_stream", None)
        if file_to_stream:
            file_to_stream.close()
        return status_code

    def test_farmer_can_submit_and_view_own_report_with_multiple_photos(self):
        self.client.force_authenticate(self.farmer_user)
        response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(
                status="approved",
                farmer=str(self.other_farmer.pk),
            ),
            format="multipart",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], QualityReport.Status.PENDING_REVIEW)
        self.assertFalse(response.data["is_verified"])
        self.assertEqual(len(response.data["images"]), 2)
        self.assertEqual(
            response.data["visual_quality_indicators"]["label"],
            "Visual Quality Indicators - informational only",
        )
        self.assertTrue(
            response.data["visual_quality_indicators"]["manual_review_required"]
        )

        detail = self.client.get(
            reverse("quality-report-detail", kwargs={"pk": response.data["id"]})
        )
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["farmer_grade"], "B")
        self.assertEqual(
            len(detail.data["visual_quality_indicators"]["images"]),
            2,
        )

    def test_quality_report_without_moisture_stores_null(self):
        self.client.force_authenticate(self.farmer_user)
        payload = self.make_report_payload(photo_count=1)
        payload.pop("moisture_percentage")

        response = self.client.post(
            reverse("quality-report-list-create"),
            payload,
            format="multipart",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["moisture_percentage"])
        report = QualityReport.objects.get(pk=response.data["id"])
        self.assertIsNone(report.moisture_percentage)

    def test_quality_report_with_blank_multipart_moisture_stores_null(self):
        self.client.force_authenticate(self.farmer_user)

        response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(
                photo_count=1,
                moisture_percentage="",
            ),
            format="multipart",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["moisture_percentage"])
        report = QualityReport.objects.get(pk=response.data["id"])
        self.assertIsNone(report.moisture_percentage)

    def test_quality_report_accepts_null_moisture_percentage(self):
        report = self.create_report()

        response = self.client.patch(
            reverse("quality-report-detail", kwargs={"pk": report.pk}),
            {"moisture_percentage": None},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertIsNone(response.data["moisture_percentage"])
        report.refresh_from_db()
        self.assertIsNone(report.moisture_percentage)

    def test_quality_report_preserves_valid_moisture_percentages(self):
        self.client.force_authenticate(self.farmer_user)

        for moisture in ("0.00", "12.50"):
            with self.subTest(moisture=moisture):
                response = self.client.post(
                    reverse("quality-report-list-create"),
                    self.make_report_payload(
                        photo_count=1,
                        moisture_percentage=moisture,
                    ),
                    format="multipart",
                )

                self.assertEqual(response.status_code, 201, response.data)
                self.assertEqual(
                    Decimal(response.data["moisture_percentage"]),
                    Decimal(moisture),
                )
                report = QualityReport.objects.get(pk=response.data["id"])
                self.assertEqual(report.moisture_percentage, Decimal(moisture))

    def test_quality_report_preserves_packaging_information_verbatim(self):
        self.client.force_authenticate(self.farmer_user)
        packaging_information = "Stored in a clean, dry container"

        response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(
                photo_count=1,
                packaging_information=packaging_information,
            ),
            format="multipart",
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(
            response.data["packaging_information"],
            packaging_information,
        )
        report = QualityReport.objects.get(pk=response.data["id"])
        self.assertEqual(report.packaging_information, packaging_information)
        list_response = self.client.get(reverse("quality-report-list-create"))
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(
            list_response.data[0]["packaging_information"],
            packaging_information,
        )

    def test_multiple_uploaded_images_are_analyzed_independently(self):
        analyses = [
            {
                "status": "analyzed",
                "manual_review_required": True,
                "image_marker": marker,
            }
            for marker in ("first", "second")
        ]
        self.client.force_authenticate(self.farmer_user)

        with patch(
            "products.serializers.analyze_visual_quality",
            side_effect=analyses,
        ) as analyze:
            response = self.client.post(
                reverse("quality-report-list-create"),
                self.make_report_payload(photo_count=2),
                format="multipart",
            )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(analyze.call_count, 2)
        results = response.data["visual_quality_indicators"]["images"]
        self.assertEqual(
            [item["result"]["image_marker"] for item in results],
            ["first", "second"],
        )
        report = QualityReport.objects.get(pk=response.data["id"])
        self.assertEqual(report.status, QualityReport.Status.PENDING_REVIEW)
        self.assertEqual(report.review_history.count(), 0)
        self.assertIsNone(report.ai_confidence)
        self.assertEqual(report.ai_engine, "opencv-visual-indicators-v1")
        self.assertIsNotNone(report.ai_assessed_at)
        self.assertTrue(report.ai_manual_review_required)

    def test_reinspection_upload_refreshes_analysis_and_preserves_history(self):
        report = self.create_report()
        reviewed = self.review(
            report,
            QualityReview.Action.REINSPECTION_REQUESTED,
        )
        self.assertEqual(reviewed.status_code, 201)
        self.client.force_authenticate(self.farmer_user)

        with patch(
            "products.serializers.analyze_visual_quality",
            return_value={
                "status": "manual_review",
                "manual_review_required": True,
                "warnings": [{"code": "test_fallback"}],
            },
        ) as analyze:
            response = self.client.patch(
                reverse("quality-report-detail", kwargs={"pk": report.pk}),
                {"photos": [self.make_photo("reinspection.png")]},
                format="multipart",
            )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(analyze.call_count, 1)
        report.refresh_from_db()
        self.assertEqual(report.status, QualityReport.Status.PENDING_REVIEW)
        self.assertEqual(report.review_history.count(), 1)
        self.assertEqual(
            report.ai_result["images"][0]["result"]["status"],
            "manual_review",
        )
        self.assertIsNone(report.ai_confidence)
        self.assertTrue(report.ai_manual_review_required)

    def test_low_resolution_analysis_fallback_does_not_block_submission(self):
        response = self.create_report()

        self.assertEqual(response.status, QualityReport.Status.PENDING_REVIEW)
        self.assertEqual(response.review_history.count(), 0)
        self.assertTrue(
            all(
                item["result"]["status"] == "manual_review"
                for item in response.ai_result["images"]
            )
        )
        self.assertTrue(response.ai_manual_review_required)
        self.assertIsNone(response.ai_confidence)

    def test_analysis_storage_read_failure_uses_safe_fallback_and_continues(self):
        self.client.force_authenticate(self.farmer_user)
        with patch(
            "products.serializers.analyze_visual_quality",
            side_effect=[OSError("private storage path"), {"status": "analyzed"}],
        ):
            response = self.client.post(
                reverse("quality-report-list-create"),
                self.make_report_payload(photo_count=2),
                format="multipart",
            )

        self.assertEqual(response.status_code, 201, response.data)
        results = response.data["visual_quality_indicators"]["images"]
        self.assertEqual(results[0]["result"]["status"], "manual_review")
        self.assertEqual(
            results[0]["result"]["warnings"][0]["code"],
            "analysis_unavailable",
        )
        self.assertEqual(results[1]["result"]["status"], "analyzed")

    def test_farmer_cannot_submit_for_another_farmers_product(self):
        self.client.force_authenticate(self.farmer_user)
        response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(product=self.other_product),
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(QualityReport.objects.exists())

    def test_farmer_cannot_read_or_change_another_farmers_report_or_analysis(self):
        report = self.create_report()
        self.assertTrue(report.ai_result["images"])
        self.client.force_authenticate(self.other_farmer_user)

        detail = reverse("quality-report-detail", kwargs={"pk": report.pk})
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(
            self.client.patch(detail, {"description": "changed"}).status_code,
            404,
        )

    def test_customer_cannot_create_or_review_quality_reports(self):
        report = self.create_report()
        self.client.force_authenticate(self.customer_user)

        create_response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(),
            format="multipart",
        )
        review_response = self.review(
            report,
            QualityReview.Action.APPROVED,
            user=self.customer_user,
        )

        self.assertEqual(create_response.status_code, 403)
        self.assertEqual(review_response.status_code, 403)
        self.assertEqual(report.review_history.count(), 0)

    def test_non_staff_cannot_perform_any_review_action(self):
        report = self.create_report()
        self.client.force_authenticate(self.farmer_user)

        for action in QualityReview.Action.values:
            with self.subTest(action=action):
                response = self.review(report, action, user=self.farmer_user)
                self.assertEqual(response.status_code, 403)

        self.assertEqual(report.review_history.count(), 0)
        report.refresh_from_db()
        self.assertEqual(report.status, QualityReport.Status.PENDING_REVIEW)

    def test_staff_can_approve_reject_and_request_reinspection(self):
        for action in QualityReview.Action.values:
            with self.subTest(action=action):
                report = self.create_report()
                response = self.review(report, action)

                self.assertEqual(response.status_code, 201, response.data)
                report.refresh_from_db()
                self.assertEqual(report.status, action)
                review = report.review_history.get()
                self.assertEqual(review.reviewer, self.staff_user)
                self.assertEqual(review.action, action)
                self.assertEqual(review.remarks, f"Review: {action}.")

    def test_staff_token_login_grants_access_to_admin_quality_api(self):
        login = self.client.post(
            reverse("login"),
            {"username": self.staff_user.username, "password": "test-password"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.data["role"], "admin")
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {login.data['token']}",
        )

        response = self.client.get(reverse("admin-quality-report-list"))
        self.assertEqual(response.status_code, 200)

    def test_each_review_action_is_preserved_in_immutable_history(self):
        report = self.create_report()

        approved = self.review(report, QualityReview.Action.APPROVED)
        reinspect = self.review(
            report,
            QualityReview.Action.REINSPECTION_REQUESTED,
        )

        self.assertEqual(approved.status_code, 201)
        self.assertEqual(reinspect.status_code, 201)
        self.assertEqual(report.review_history.count(), 2)
        self.assertEqual(
            list(report.review_history.values_list("action", flat=True)),
            [
                QualityReview.Action.APPROVED,
                QualityReview.Action.REINSPECTION_REQUESTED,
            ],
        )

    def test_farmer_cannot_modify_an_approved_report(self):
        report = self.create_report()
        self.assertEqual(
            self.review(report, QualityReview.Action.APPROVED).status_code,
            201,
        )
        self.client.force_authenticate(self.farmer_user)

        response = self.client.patch(
            reverse("quality-report-detail", kwargs={"pk": report.pk}),
            {"description": "Attempt to change approved report."},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_public_quality_api_never_labels_unapproved_data_as_verified(self):
        report = self.create_report()

        response = self.client.get(
            reverse("product-quality", kwargs={"product_id": self.product.pk})
        )

        self.assertEqual(response.status_code, 200)
        public_report = response.data["quality_report"]
        self.assertFalse(public_report["is_verified"])
        self.assertEqual(
            public_report["admin_verification"]["status"],
            "not_verified",
        )
        self.assertEqual(
            public_report,
            {
                "admin_verification": {"status": "not_verified"},
                "is_verified": False,
            },
        )

    def test_public_quality_api_hides_rejected_report_details(self):
        report = self.create_report()
        reviewed = self.review(report, QualityReview.Action.REJECTED)
        self.assertEqual(reviewed.status_code, 201)

        response = self.client.get(
            reverse("product-quality", kwargs={"product_id": self.product.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["quality_report"],
            {
                "admin_verification": {"status": "not_verified"},
                "is_verified": False,
            },
        )

    def test_staff_can_view_visual_analysis(self):
        report = self.create_report()
        self.client.force_authenticate(self.staff_user)

        response = self.client.get(
            reverse("admin-quality-report-detail", kwargs={"pk": report.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["visual_quality_indicators"]["label"],
            "Visual Quality Indicators - informational only",
        )
        self.assertEqual(
            response.data["ai_engine"],
            "opencv-visual-indicators-v1",
        )

    def test_public_quality_api_shows_approval_without_reviewer_details(self):
        report = self.create_report()
        self.assertEqual(
            self.review(report, QualityReview.Action.APPROVED).status_code,
            201,
        )

        response = self.client.get(
            reverse("product-quality", kwargs={"product_id": self.product.pk})
        )

        public_report = response.data["quality_report"]
        self.assertTrue(public_report["is_verified"])
        self.assertEqual(
            public_report["admin_verification"]["status"],
            "verified",
        )
        self.assertEqual(
            set(public_report),
            {
                "id",
                "farmer_submitted",
                "admin_verification",
                "is_verified",
                "images",
            },
        )
        self.assertEqual(
            set(public_report["farmer_submitted"]),
            {
                "grade",
                "harvest_date",
                "variety",
                "storage_method",
                "cleaning_status",
                "packaging_information",
                "moisture_percentage",
                "description",
            },
        )
        self.assertEqual(public_report["farmer_submitted"]["grade"], "B")
        self.assertEqual(len(public_report["images"]), 2)
        self.assertNotIn("reviewer_username", public_report)

    def test_quality_photos_are_served_only_to_owner_staff_or_after_approval(self):
        report = self.create_report()
        image = report.images.first()
        api_url = reverse("quality-report-image", kwargs={"pk": image.pk})

        self.client.force_authenticate(None)
        self.assertEqual(self.get_image_status(api_url), 403)
        self.assertEqual(self.get_image_status(image.image.url), 403)

        self.client.force_authenticate(self.other_farmer_user)
        self.assertEqual(self.get_image_status(api_url), 403)

        self.client.force_authenticate(self.farmer_user)
        self.assertEqual(self.get_image_status(api_url), 200)

        self.client.force_authenticate(self.staff_user)
        self.assertEqual(self.get_image_status(api_url), 200)

        self.assertEqual(
            self.review(report, QualityReview.Action.APPROVED).status_code,
            201,
        )
        self.client.force_authenticate(None)
        self.assertEqual(self.get_image_status(api_url), 200)
        self.assertEqual(self.get_image_status(image.image.url), 200)

    def test_quality_submission_validates_image_content_and_fields(self):
        self.client.force_authenticate(self.farmer_user)
        invalid_image_response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(
                photos=[SimpleUploadedFile("bad.png", b"not an image")]
            ),
            format="multipart",
        )
        invalid_field_response = self.client.post(
            reverse("quality-report-list-create"),
            self.make_report_payload(farmer_grade="D", moisture_percentage="101"),
            format="multipart",
        )

        self.assertEqual(invalid_image_response.status_code, 400)
        self.assertEqual(invalid_field_response.status_code, 400)
        self.assertFalse(QualityReport.objects.exists())

    def test_existing_product_list_and_detail_apis_remain_available(self):
        list_response = self.client.get(reverse("product-list-create"))
        detail_response = self.client.get(
            reverse("product-detail", kwargs={"pk": self.product.pk})
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(detail_response.status_code, 200)
        self.assertEqual(detail_response.data["id"], self.product.pk)

    def test_public_product_list_can_filter_by_seller_and_hides_unavailable(self):
        unavailable_product = self.create_product(self.farmer, "Unavailable")
        unavailable_product.is_available = False
        unavailable_product.save(update_fields=["is_available"])

        response = self.client.get(
            reverse("product-list-create"),
            {"seller_id": self.farmer.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in response.data],
            [self.product.pk],
        )
