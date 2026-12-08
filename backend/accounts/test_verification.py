from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import (
    FarmerVerificationAudit,
    FarmerVerificationDocument,
    UserProfile,
)


class FarmerVerificationApiTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        media_settings = override_settings(
            MEDIA_ROOT=self.media_dir.name,
            PRIVATE_MEDIA_ROOT=self.media_dir.name,
        )
        media_settings.enable()
        self.addCleanup(media_settings.disable)
        self.client = APIClient()
        self.farmer = self.create_profile("farmer", "farmer", "1111111111")
        self.customer = self.create_profile(
            "customer",
            "customer",
            "2222222222",
        )
        self.admin = get_user_model().objects.create_user(
            username="verification-admin",
            password="test-password",
            is_staff=True,
        )

    def create_profile(self, username, role, mobile, **profile_fields):
        user = get_user_model().objects.create_user(
            username=username,
            password="test-password",
            first_name=username.title(),
        )
        return UserProfile.objects.create(
            user=user,
            role=role,
            mobile=mobile,
            farm_name="Farm name",
            village="Village",
            taluk="Taluk",
            district="District",
            farming_type="organic",
            crops_grown="Ragi",
            farm_size="1.50",
            **profile_fields,
        )

    def profile_picture_upload(self):
        image_data = BytesIO()
        Image.new("RGB", (4, 4), color="green").save(image_data, format="PNG")
        return SimpleUploadedFile(
            "profile.png",
            image_data.getvalue(),
            content_type="image/png",
        )

    def decision(self, farmer, status, reason=None, client=None):
        payload = {"status": status}
        if reason is not None:
            payload["reason"] = reason
        return (client or self.client).post(
            reverse(
                "admin-farmer-verification-decision",
                kwargs={"pk": farmer.pk},
            ),
            payload,
            format="json",
        )

    def test_existing_legacy_flag_is_preserved_without_approval(self):
        legacy = self.create_profile(
            "legacy-farmer",
            "farmer",
            "3333333333",
            is_verified_farmer=True,
        )

        legacy.refresh_from_db()
        self.assertTrue(legacy.is_verified_farmer)
        self.assertEqual(
            legacy.verification_status,
            UserProfile.VerificationStatus.PENDING,
        )

    def test_non_admin_cannot_decide_verification(self):
        self.client.force_authenticate(self.customer.user)

        response = self.decision(
            self.farmer,
            UserProfile.VerificationStatus.APPROVED,
        )

        self.assertEqual(response.status_code, 403)
        self.farmer.refresh_from_db()
        self.assertEqual(
            self.farmer.verification_status,
            UserProfile.VerificationStatus.PENDING,
        )

    def test_admin_can_approve_suspend_and_restore_with_audit(self):
        self.client.force_authenticate(self.admin)
        approve = self.decision(
            self.farmer,
            UserProfile.VerificationStatus.APPROVED,
        )
        self.assertEqual(approve.status_code, 200)
        self.farmer.refresh_from_db()
        self.assertTrue(self.farmer.is_verified_farmer)

        no_reason = self.decision(
            self.farmer,
            UserProfile.VerificationStatus.SUSPENDED,
        )
        self.assertEqual(no_reason.status_code, 400)
        suspend = self.decision(
            self.farmer,
            UserProfile.VerificationStatus.SUSPENDED,
            "Please clarify the reported farm details.",
        )
        self.assertEqual(suspend.status_code, 200)
        restore = self.decision(
            self.farmer,
            UserProfile.VerificationStatus.APPROVED,
            "Reviewed the updated farm details.",
        )
        self.assertEqual(restore.status_code, 200)

        audits = list(
            FarmerVerificationAudit.objects.filter(farmer=self.farmer).order_by(
                "created_at",
                "pk",
            )
        )
        self.assertEqual(len(audits), 3)
        self.assertEqual(audits[0].previous_status, "pending")
        self.assertEqual(audits[0].new_status, "approved")
        self.assertEqual(audits[0].actor, self.admin)
        self.assertEqual(audits[1].reason, "Please clarify the reported farm details.")
        self.farmer.refresh_from_db()
        self.assertEqual(
            self.farmer.verification_status,
            UserProfile.VerificationStatus.APPROVED,
        )
        self.assertTrue(self.farmer.is_verified_farmer)

    def test_rejection_and_more_information_require_reasons(self):
        self.client.force_authenticate(self.admin)
        for status in (
            UserProfile.VerificationStatus.REJECTED,
            UserProfile.VerificationStatus.MORE_INFO_REQUIRED,
        ):
            with self.subTest(status=status):
                farmer = self.create_profile(
                    f"farmer-{status}",
                    "farmer",
                    f"55555555{len(status):02d}",
                )
                response = self.decision(farmer, status)
                self.assertEqual(response.status_code, 400)
                response = self.decision(farmer, status, "Please add details.")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["verification_status"], status)

    def test_farmer_cannot_change_verification_status_in_profile_patch(self):
        self.client.force_authenticate(self.farmer.user)

        response = self.client.patch(
            reverse("profile"),
            {"verification_status": "approved", "is_verified_farmer": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.farmer.refresh_from_db()
        self.assertEqual(
            self.farmer.verification_status,
            UserProfile.VerificationStatus.PENDING,
        )
        self.assertFalse(response.data["is_verified_farmer"])

    def test_changing_verified_farm_details_resets_status_and_records_audit(self):
        changes = (
            ("farm_name", "Updated farm"),
            ("village", "Updated village"),
            ("taluk", "Updated taluk"),
            ("district", "Updated district"),
            ("farming_type", "mixed"),
            ("crops_grown", "Wheat"),
            ("farm_size", "2.75"),
        )

        for index, (field, value) in enumerate(changes):
            with self.subTest(field=field):
                farmer = self.create_profile(
                    f"approved-farmer-{index}",
                    "farmer",
                    f"7777777{index:03d}",
                    verification_status=UserProfile.VerificationStatus.APPROVED,
                    is_verified_farmer=True,
                    is_public_profile=True,
                )
                self.client.force_authenticate(farmer.user)

                response = self.client.patch(
                    reverse("profile"),
                    {field: value},
                    format="json",
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["verification_status"], "pending")
                self.assertFalse(response.data["is_verified_farmer"])
                self.assertTrue(response.data["is_public_profile"])
                farmer.refresh_from_db()
                self.assertEqual(
                    farmer.verification_status,
                    UserProfile.VerificationStatus.PENDING,
                )
                self.assertFalse(farmer.is_verified_farmer)
                audit = FarmerVerificationAudit.objects.get(farmer=farmer)
                self.assertEqual(
                    audit.previous_status,
                    UserProfile.VerificationStatus.APPROVED,
                )
                self.assertEqual(
                    audit.new_status,
                    UserProfile.VerificationStatus.PENDING,
                )
                self.assertEqual(audit.actor, farmer.user)
                self.assertIn("re-verification is required", audit.reason.lower())

    def test_unrelated_profile_updates_do_not_reset_approved_verification(self):
        farmer = self.create_profile(
            "approved-unrelated-update",
            "farmer",
            "8888888888",
            verification_status=UserProfile.VerificationStatus.APPROVED,
            is_verified_farmer=True,
            is_public_profile=True,
        )
        self.client.force_authenticate(farmer.user)

        response = self.client.patch(
            reverse("profile"),
            {
                "farm_name": farmer.farm_name,
                "preferred_language": "English",
                "profile_picture": self.profile_picture_upload(),
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        farmer.refresh_from_db()
        self.assertEqual(
            farmer.verification_status,
            UserProfile.VerificationStatus.APPROVED,
        )
        self.assertTrue(farmer.is_verified_farmer)
        self.assertTrue(farmer.is_public_profile)
        self.assertEqual(farmer.preferred_language, "English")
        self.assertTrue(farmer.profile_picture)
        self.assertFalse(
            FarmerVerificationAudit.objects.filter(farmer=farmer).exists()
        )

    def test_non_approved_farm_detail_updates_keep_the_current_status(self):
        farmer = self.create_profile(
            "rejected-farmer-update",
            "farmer",
            "9999999999",
            verification_status=UserProfile.VerificationStatus.REJECTED,
            is_public_profile=True,
        )
        self.client.force_authenticate(farmer.user)

        response = self.client.patch(
            reverse("profile"),
            {"farm_name": "Updated rejected farm"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        farmer.refresh_from_db()
        self.assertEqual(farmer.farm_name, "Updated rejected farm")
        self.assertEqual(
            farmer.verification_status,
            UserProfile.VerificationStatus.REJECTED,
        )
        self.assertFalse(farmer.is_verified_farmer)
        self.assertTrue(farmer.is_public_profile)
        self.assertFalse(
            FarmerVerificationAudit.objects.filter(farmer=farmer).exists()
        )

    def test_farmer_can_upload_document_and_only_owner_or_admin_can_download(self):
        self.client.force_authenticate(self.farmer.user)
        upload = SimpleUploadedFile(
            "farm-proof.pdf",
            b"%PDF-1.4 example document",
            content_type="application/pdf",
        )
        response = self.client.post(
            reverse("farmer-verification-document-upload"),
            {"file": upload},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201)
        document = FarmerVerificationDocument.objects.get()
        self.addCleanup(lambda: document.file.delete(save=False))
        self.assertEqual(response.data["status"], "submitted")
        self.assertNotIn("file", response.data)

        download_url = reverse(
            "farmer-verification-document-download",
            kwargs={"pk": document.pk},
        )
        self.client.force_authenticate(self.customer.user)
        self.assertEqual(self.client.get(download_url).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(download_url).status_code, 401)
        self.assertEqual(
            self.client.get(f"/media/{document.file.name}").status_code,
            404,
        )

        self.client.force_authenticate(self.farmer.user)
        owner_response = self.client.get(download_url)
        self.assertEqual(owner_response.status_code, 200)
        # Close only the file; response.close() also fires request_finished.
        owner_response._resource_closers[0]()
        self.client.force_authenticate(self.admin)
        admin_response = self.client.get(download_url)
        self.assertEqual(admin_response.status_code, 200)
        self.assertIn("private, no-store", admin_response["Cache-Control"])
        admin_response._resource_closers[0]()

    def test_invalid_verification_document_is_rejected(self):
        self.client.force_authenticate(self.farmer.user)
        upload = SimpleUploadedFile(
            "not-a-pdf.pdf",
            b"not a pdf",
            content_type="application/pdf",
        )

        response = self.client.post(
            reverse("farmer-verification-document-upload"),
            {"file": upload},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(FarmerVerificationDocument.objects.exists())

    def test_oversized_verification_document_is_rejected(self):
        self.client.force_authenticate(self.farmer.user)
        upload = SimpleUploadedFile(
            "large-proof.pdf",
            b"x" * (10 * 1024 * 1024 + 1),
            content_type="application/pdf",
        )

        response = self.client.post(
            reverse("farmer-verification-document-upload"),
            {"file": upload},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(FarmerVerificationDocument.objects.exists())
