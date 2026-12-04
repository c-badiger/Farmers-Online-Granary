from pathlib import Path

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from accounts.models import UserProfile
from .models import FPO, FPOJoinRequest
from .validators import MAX_FPO_DOCUMENT_SIZE, validate_registration_document
from .views import FPORegistrationDocumentView


class FPOAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner_user = user_model.objects.create_user(
            username="fpo-owner",
            password="test-password",
        )
        self.owner = UserProfile.objects.create(
            user=self.owner_user,
            role="farmer",
            mobile="1111111111",
        )
        self.farmer_user = user_model.objects.create_user(
            username="joining-farmer",
            password="test-password",
        )
        self.farmer = UserProfile.objects.create(
            user=self.farmer_user,
            role="farmer",
            mobile="2222222222",
        )
        self.other_farmer_user = user_model.objects.create_user(
            username="other-farmer",
            password="test-password",
        )
        self.other_farmer = UserProfile.objects.create(
            user=self.other_farmer_user,
            role="farmer",
            mobile="3333333333",
        )
        self.customer_user = user_model.objects.create_user(
            username="customer",
            password="test-password",
        )
        UserProfile.objects.create(
            user=self.customer_user,
            role="customer",
            mobile="4444444444",
        )
        self.admin_user = user_model.objects.create_user(
            username="granary-admin",
            password="test-password",
            is_staff=True,
        )
        self.client = APIClient()

    def tearDown(self):
        for fpo in FPO.objects.all():
            if fpo.registration_document:
                fpo.registration_document.delete(save=False)

    @staticmethod
    def document(name="registration.pdf", content=b"%PDF-1.4\nFPO registration"):
        return SimpleUploadedFile(
            name,
            content,
            content_type="application/pdf",
        )

    def registration_data(self, **overrides):
        data = {
            "name": "Green Valley FPO",
            "description": "A farmer producer organisation.",
            "legal_organisation_type": FPO.LegalOrganisationType.PRODUCER_COMPANY,
            "registration_number": "FPO-123",
            "district": "Dharwad",
            "taluk": "Hubballi",
            "village": "Unkal",
            "main_crops": ["Ragi", "Tur"],
            "contact_mobile": "08012345678",
            "contact_email": "contact@example.com",
            "authorised_person_name": "FPO Owner",
            "authorised_person_mobile": "08087654321",
            "registration_document": self.document(),
        }
        data.update(overrides)
        return data

    def create_fpo(self, *, submitted_by=None, status=FPO.Status.PENDING):
        reviewed = status != FPO.Status.PENDING
        return FPO.objects.create(
            name=f"Test FPO {FPO.objects.count()}",
            description="A test organisation.",
            legal_organisation_type=FPO.LegalOrganisationType.COOPERATIVE_SOCIETY,
            registration_number="TEST-123",
            district="Dharwad",
            taluk="Hubballi",
            village="Unkal",
            main_crops=["Ragi", "Tur"],
            contact_mobile="08012345678",
            contact_email="fpo@example.com",
            authorised_person_name="FPO Owner",
            authorised_person_mobile="08087654321",
            registration_document=self.document(),
            submitted_by=submitted_by or self.owner,
            status=status,
            reviewed_by=self.admin_user if reviewed else None,
            reviewed_at=timezone.now() if reviewed else None,
            admin_review_remarks="Reviewed" if reviewed else "",
        )

    def create_join_request(self, fpo, *, farmer=None, status=FPOJoinRequest.Status.PENDING):
        return FPOJoinRequest.objects.create(
            fpo=fpo,
            farmer=farmer or self.farmer,
            status=status,
        )

    def test_farmer_registration_creates_pending_fpo_and_ignores_protected_fields(self):
        self.client.force_authenticate(user=self.owner_user)
        response = self.client.post(
            reverse("fpo-registration-list-create"),
            self.registration_data(
                status=FPO.Status.APPROVED,
                admin_review_remarks="Forged approval",
                reviewed_by=self.admin_user.pk,
            ),
            format="multipart",
        )

        self.assertEqual(response.status_code, 201)
        fpo = FPO.objects.get(pk=response.data["id"])
        self.assertEqual(fpo.status, FPO.Status.PENDING)
        self.assertEqual(fpo.submitted_by, self.owner)
        self.assertEqual(fpo.admin_review_remarks, "")
        self.assertIsNone(fpo.reviewed_by)
        self.assertEqual(response.data["status"], FPO.Status.PENDING)
        self.assertIn("registration_document_url", response.data)

    def test_customer_cannot_register_an_fpo(self):
        self.client.force_authenticate(user=self.customer_user)
        response = self.client.post(
            reverse("fpo-registration-list-create"),
            self.registration_data(),
            format="multipart",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(FPO.objects.count(), 0)

    def test_farmer_cannot_review_an_fpo_registration(self):
        fpo = self.create_fpo()
        self.client.force_authenticate(user=self.owner_user)
        response = self.client.post(
            reverse("fpo-admin-registration-review", kwargs={"pk": fpo.pk}),
            {"action": FPO.Status.APPROVED},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        fpo.refresh_from_db()
        self.assertEqual(fpo.status, FPO.Status.PENDING)

    def test_admin_can_approve_and_reject_fpo_registrations(self):
        pending = self.create_fpo()
        to_reject = self.create_fpo()
        self.client.force_authenticate(user=self.admin_user)

        approved_response = self.client.post(
            reverse("fpo-admin-registration-review", kwargs={"pk": pending.pk}),
            {"action": FPO.Status.APPROVED, "remarks": "Documents verified."},
            format="json",
        )
        rejected_response = self.client.post(
            reverse("fpo-admin-registration-review", kwargs={"pk": to_reject.pk}),
            {"action": FPO.Status.REJECTED, "remarks": "Registration number unclear."},
            format="json",
        )

        self.assertEqual(approved_response.status_code, 200)
        self.assertEqual(rejected_response.status_code, 200)
        pending.refresh_from_db()
        to_reject.refresh_from_db()
        self.assertEqual(pending.status, FPO.Status.APPROVED)
        self.assertEqual(pending.reviewed_by, self.admin_user)
        self.assertEqual(pending.admin_review_remarks, "Documents verified.")
        self.assertEqual(to_reject.status, FPO.Status.REJECTED)

    def test_public_directory_only_lists_approved_fpos_and_supports_filters(self):
        approved = self.create_fpo(status=FPO.Status.APPROVED)
        self.create_fpo()
        self.create_fpo(status=FPO.Status.REJECTED)

        response = self.client.get(
            reverse("fpo-public-list"),
            {"district": "dharwad", "taluk": "HUBBALLI", "crop": "Tur"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [approved.pk])
        self.assertNotIn("registration_document", response.data["results"][0])
        self.assertNotIn("admin_review_remarks", response.data["results"][0])

    def test_pending_and_rejected_fpo_details_are_not_public(self):
        pending = self.create_fpo()
        rejected = self.create_fpo(status=FPO.Status.REJECTED)

        for fpo in (pending, rejected):
            with self.subTest(status=fpo.status):
                response = self.client.get(
                    reverse("fpo-public-detail", kwargs={"pk": fpo.pk})
                )
                self.assertEqual(response.status_code, 404)

    def test_farmer_can_submit_a_join_request(self):
        fpo = self.create_fpo(status=FPO.Status.APPROVED)
        self.client.force_authenticate(user=self.farmer_user)

        response = self.client.post(
            reverse("fpo-join-requests", kwargs={"fpo_id": fpo.pk}),
            {"message": "I grow ragi and tur."},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        join_request = FPOJoinRequest.objects.get(pk=response.data["id"])
        self.assertEqual(join_request.farmer, self.farmer)
        self.assertEqual(join_request.status, FPOJoinRequest.Status.PENDING)
        self.assertEqual(join_request.message, "I grow ragi and tur.")

    def test_duplicate_pending_join_requests_are_blocked(self):
        fpo = self.create_fpo(status=FPO.Status.APPROVED)
        self.create_join_request(fpo)
        self.client.force_authenticate(user=self.farmer_user)

        response = self.client.post(
            reverse("fpo-join-requests", kwargs={"fpo_id": fpo.pk}),
            {"message": "Please consider my request."},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(FPOJoinRequest.objects.filter(fpo=fpo, farmer=self.farmer).count(), 1)

    def test_farmer_cannot_request_to_join_their_own_fpo(self):
        fpo = self.create_fpo(
            submitted_by=self.farmer,
            status=FPO.Status.APPROVED,
        )
        self.client.force_authenticate(user=self.farmer_user)

        response = self.client.post(
            reverse("fpo-join-requests", kwargs={"fpo_id": fpo.pk}),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(FPOJoinRequest.objects.filter(fpo=fpo).exists())

    def test_unauthorised_users_cannot_view_or_review_join_requests(self):
        fpo = self.create_fpo(status=FPO.Status.APPROVED)
        join_request = self.create_join_request(fpo)

        self.client.force_authenticate(user=self.other_farmer_user)
        list_response = self.client.get(
            reverse("fpo-join-requests", kwargs={"fpo_id": fpo.pk})
        )
        review_response = self.client.post(
            reverse("fpo-join-request-review", kwargs={"pk": join_request.pk}),
            {"action": FPOJoinRequest.Status.APPROVED},
            format="json",
        )

        self.assertEqual(list_response.status_code, 403)
        self.assertEqual(review_response.status_code, 403)
        join_request.refresh_from_db()
        self.assertEqual(join_request.status, FPOJoinRequest.Status.PENDING)

    def test_authorised_fpo_account_can_approve_and_reject_join_requests(self):
        fpo = self.create_fpo(status=FPO.Status.APPROVED)
        approve_request = self.create_join_request(fpo)
        reject_request = self.create_join_request(fpo, farmer=self.other_farmer)
        self.client.force_authenticate(user=self.owner_user)

        approve_response = self.client.post(
            reverse("fpo-join-request-review", kwargs={"pk": approve_request.pk}),
            {"action": FPOJoinRequest.Status.APPROVED, "remarks": "Welcome."},
            format="json",
        )
        reject_response = self.client.post(
            reverse("fpo-join-request-review", kwargs={"pk": reject_request.pk}),
            {"action": FPOJoinRequest.Status.REJECTED, "remarks": "Please reapply later."},
            format="json",
        )

        self.assertEqual(approve_response.status_code, 200)
        self.assertEqual(reject_response.status_code, 200)
        approve_request.refresh_from_db()
        reject_request.refresh_from_db()
        self.assertEqual(approve_request.status, FPOJoinRequest.Status.APPROVED)
        self.assertEqual(approve_request.reviewed_by, self.owner_user)
        self.assertEqual(reject_request.status, FPOJoinRequest.Status.REJECTED)

    def test_admin_can_review_join_requests(self):
        fpo = self.create_fpo(status=FPO.Status.APPROVED)
        join_request = self.create_join_request(fpo)
        self.client.force_authenticate(user=self.admin_user)

        list_response = self.client.get(
            reverse("fpo-admin-join-request-list"),
            {"fpo": fpo.pk},
        )
        response = self.client.post(
            reverse("fpo-join-request-review", kwargs={"pk": join_request.pk}),
            {"action": FPOJoinRequest.Status.APPROVED},
            format="json",
        )

        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in list_response.data["results"]],
            [join_request.pk],
        )
        self.assertEqual(response.status_code, 200)
        join_request.refresh_from_db()
        self.assertEqual(join_request.status, FPOJoinRequest.Status.APPROVED)
        self.assertEqual(join_request.reviewed_by, self.admin_user)

    def test_join_request_protected_fields_cannot_be_set_by_farmer(self):
        fpo = self.create_fpo(status=FPO.Status.APPROVED)
        self.client.force_authenticate(user=self.farmer_user)

        response = self.client.post(
            reverse("fpo-join-requests", kwargs={"fpo_id": fpo.pk}),
            {
                "message": "Join us.",
                "status": FPOJoinRequest.Status.APPROVED,
                "reviewed_by": self.admin_user.pk,
                "review_remarks": "Forged review.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        join_request = FPOJoinRequest.objects.get(pk=response.data["id"])
        self.assertEqual(join_request.status, FPOJoinRequest.Status.PENDING)
        self.assertIsNone(join_request.reviewed_by)
        self.assertEqual(join_request.review_remarks, "")

    def test_registration_document_is_private_and_accessible_to_owner_and_staff(self):
        self.client.force_authenticate(user=self.owner_user)
        create_response = self.client.post(
            reverse("fpo-registration-list-create"),
            self.registration_data(),
            format="multipart",
        )
        self.assertEqual(create_response.status_code, 201)
        fpo = FPO.objects.get(pk=create_response.data["id"])
        document_path = Path(fpo.registration_document.path)
        self.assertFalse(
            document_path.is_relative_to(Path(settings.MEDIA_ROOT))
        )

        document_url = reverse("fpo-registration-document", kwargs={"pk": fpo.pk})
        self.client.force_authenticate(user=self.other_farmer_user)
        denied_response = self.client.get(document_url)
        self.assertEqual(denied_response.status_code, 403)

        self.client.force_authenticate(user=self.admin_user)
        review_response = self.client.post(
            reverse("fpo-admin-registration-review", kwargs={"pk": fpo.pk}),
            {"action": FPO.Status.APPROVED},
            format="json",
        )
        self.assertEqual(review_response.status_code, 200)

        public_response = self.client.get(reverse("fpo-public-list"))
        self.assertEqual(len(public_response.data["results"]), 1)
        self.assertNotIn("registration_document_url", public_response.data["results"][0])
        self.assertNotIn("registration_number", public_response.data["results"][0])

        factory = APIRequestFactory()
        view = FPORegistrationDocumentView.as_view()
        for user in (self.owner_user, self.admin_user):
            with self.subTest(user=user.username):
                request = factory.get(document_url)
                force_authenticate(request, user=user)
                response = view(request, pk=fpo.pk)
                self.assertEqual(response.status_code, 200)
                self.assertIn("attachment", response["Content-Disposition"])
                response.file_to_stream.close()

    def test_private_document_download_requires_authentication(self):
        fpo = self.create_fpo()
        response = self.client.get(
            reverse("fpo-registration-document", kwargs={"pk": fpo.pk})
        )

        self.assertEqual(response.status_code, 401)

    def test_document_validator_rejects_invalid_type_and_oversized_file(self):
        invalid_type = SimpleUploadedFile("registration.txt", b"not a document")
        oversized = SimpleUploadedFile(
            "registration.pdf",
            b"%PDF-" + b"x" * MAX_FPO_DOCUMENT_SIZE,
        )

        with self.assertRaises(ValidationError):
            validate_registration_document(invalid_type)
        with self.assertRaises(ValidationError):
            validate_registration_document(oversized)

