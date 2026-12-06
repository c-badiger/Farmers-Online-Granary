from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import UserProfile
from accounts.validators import (
    MAX_PROFILE_PICTURE_SIZE,
    validate_profile_picture,
)
from rest_framework.test import APIClient


class RegistrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def farmer_payload(self):
        return {
            "username": "farmer-register",
            "first_name": "Farm User",
            "email": "farmer@example.com",
            "password": "test-password-123",
            "role": "farmer",
            "mobile": "8888888888",
            "village": "Green Village",
            "taluk": "North Taluk",
            "district": "Sample District",
            "farm_name": "Green Acres",
            "farming_type": "organic",
            "crops_grown": "Ragi, tomato",
            "farm_size": "2.50",
        }

    def test_farmer_registration_saves_farm_details_and_hashes_password(self):
        response = self.client.post(
            reverse("register"),
            self.farmer_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="farmer-register")
        profile = user.profile
        self.assertTrue(user.check_password("test-password-123"))
        self.assertEqual(profile.role, "farmer")
        self.assertEqual(profile.farm_name, "Green Acres")
        self.assertEqual(profile.village, "Green Village")
        self.assertEqual(profile.taluk, "North Taluk")
        self.assertEqual(profile.district, "Sample District")
        self.assertEqual(profile.farming_type, "organic")
        self.assertEqual(profile.crops_grown, "Ragi, tomato")
        self.assertEqual(str(profile.farm_size), "2.50")
        self.assertFalse(profile.is_public_profile)
        self.assertEqual(
            profile.verification_status,
            UserProfile.VerificationStatus.PENDING,
        )
        self.assertEqual(
            response.data,
            {"username": "farmer-register", "role": "farmer"},
        )

    def test_customer_registration_works_without_farm_fields(self):
        payload = {
            "username": "customer-register",
            "first_name": "Customer User",
            "email": "customer@example.com",
            "password": "test-password-123",
            "role": "customer",
            "mobile": "9999999999",
            "village": "",
            "taluk": "",
            "district": "",
        }

        response = self.client.post(
            reverse("register"),
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        user = get_user_model().objects.get(username="customer-register")
        self.assertEqual(user.profile.role, "customer")
        self.assertEqual(user.profile.farm_name, "")
        self.assertEqual(user.profile.farming_type, "")
        self.assertEqual(user.profile.crops_grown, "")
        self.assertIsNone(user.profile.farm_size)
        self.assertEqual(
            response.data,
            {"username": "customer-register", "role": "customer"},
        )

    def test_invalid_farming_type_is_rejected(self):
        payload = self.farmer_payload()
        payload["farming_type"] = "unverified"

        response = self.client.post(
            reverse("register"),
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("farming_type", response.data)
        self.assertFalse(
            get_user_model().objects.filter(username="farmer-register").exists()
        )

    def test_zero_and_negative_farm_sizes_are_rejected(self):
        for farm_size in ("0", "-1"):
            payload = self.farmer_payload()
            payload["username"] = "farmer-size-" + farm_size.replace("-", "neg")
            payload["mobile"] = "777777777" + ("0" if farm_size == "0" else "1")
            payload["farm_size"] = farm_size

            response = self.client.post(
                reverse("register"),
                payload,
                format="json",
            )

            self.assertEqual(response.status_code, 400)
            self.assertIn("farm_size", response.data)

    def test_farmer_registration_requires_farm_fields(self):
        payload = self.farmer_payload()
        payload.pop("crops_grown")

        response = self.client.post(
            reverse("register"),
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("crops_grown", response.data)


class PublicFarmerProfileAPITests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        media_settings = override_settings(MEDIA_ROOT=self.media_dir.name)
        media_settings.enable()
        self.addCleanup(media_settings.disable)

        self.client = APIClient()
        self.public_farmer = self.create_profile(
            username="public-farmer",
            mobile="1111111111",
            first_name="Asha",
            last_name="Rao",
            is_public_profile=True,
            farm_name="Sunrise Farm",
            village="Nagasandra",
            taluk="North Taluk",
            district="Mysuru",
            farming_type="organic",
            crops_grown="Ragi, Tomato",
            farm_size="2.50",
            is_verified_farmer=True,
            verification_status=UserProfile.VerificationStatus.APPROVED,
        )
        self.private_farmer = self.create_profile(
            username="private-farmer",
            mobile="2222222222",
            first_name="Ravi",
            is_public_profile=False,
        )
        self.customer = self.create_profile(
            username="public-customer",
            mobile="3333333333",
            role="customer",
            first_name="Customer",
            is_public_profile=True,
        )

    def create_profile(
        self,
        username,
        mobile,
        role="farmer",
        first_name="",
        last_name="",
        **profile_fields,
    ):
        user = get_user_model().objects.create_user(
            username=username,
            password="test-password",
            first_name=first_name,
            last_name=last_name,
            email=f"{username}@example.com",
        )
        return UserProfile.objects.create(
            user=user,
            role=role,
            mobile=mobile,
            **profile_fields,
        )

    def profile_picture_upload(self, name="farmer.png"):
        image_data = BytesIO()
        Image.new("RGB", (4, 4), color="green").save(image_data, format="PNG")
        return SimpleUploadedFile(
            name,
            image_data.getvalue(),
            content_type="image/png",
        )

    def test_public_listing_excludes_private_profiles_and_customers(self):
        response = self.client.get(reverse("public-farmer-list"))

        self.assertEqual(response.status_code, 200)
        profile_ids = [item["id"] for item in response.data]
        self.assertEqual(profile_ids, [self.public_farmer.pk])
        self.assertNotIn(self.private_farmer.pk, profile_ids)
        self.assertNotIn(self.customer.pk, profile_ids)
        self.assertEqual(response.data[0]["mobile"], "1111111111")
        for item in response.data:
            self.assertNotIn("email", item)
            self.assertNotIn("password", item)
            self.assertNotIn("token", item)
            self.assertNotIn("auth_token", item)

    def test_public_listing_search_and_filters(self):
        list_url = reverse("public-farmer-list")
        queries = [
            {"search": "Asha Rao"},
            {"search": "Sunrise"},
            {"search": "Nagasandra"},
            {"search": "Mysuru"},
            {"district": "Mysuru"},
            {"farming_type": "organic"},
            {"crop": "tomato"},
        ]

        for query in queries:
            with self.subTest(query=query):
                response = self.client.get(list_url, query)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    [item["id"] for item in response.data],
                    [self.public_farmer.pk],
                )

    def test_public_profile_detail_contains_only_public_profile_fields(self):
        response = self.client.get(
            reverse(
                "public-farmer-detail",
                kwargs={"pk": self.public_farmer.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["display_name"], "Asha Rao")
        self.assertEqual(response.data["farm_name"], "Sunrise Farm")
        self.assertEqual(response.data["mobile"], "1111111111")
        self.assertTrue(response.data["is_verified_farmer"])
        self.assertTrue(response.data["is_public_profile"])
        for private_field in (
            "email",
            "password",
            "user",
            "preferred_language",
            "token",
            "auth_token",
        ):
            self.assertNotIn(private_field, response.data)

    def test_private_farmer_and_customer_details_return_404(self):
        for profile in (self.private_farmer, self.customer):
            with self.subTest(profile=profile.pk):
                response = self.client.get(
                    reverse(
                        "public-farmer-detail",
                        kwargs={"pk": profile.pk},
                    )
                )
                self.assertEqual(response.status_code, 404)

    def test_legacy_verified_flag_does_not_grant_public_verified_badge(self):
        legacy_farmer = self.create_profile(
            username="legacy-farmer",
            mobile="4444444444",
            is_public_profile=True,
            is_verified_farmer=True,
        )

        response = self.client.get(
            reverse(
                "public-farmer-detail",
                kwargs={"pk": legacy_farmer.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["is_verified_farmer"])
        self.assertNotIn("verification_status", response.data)
        self.assertNotIn("verification_history", response.data)
        self.assertNotIn("verification_documents", response.data)
        legacy_farmer.refresh_from_db()
        self.assertTrue(legacy_farmer.is_verified_farmer)

    def test_farmer_can_update_own_visibility_and_profile_fields(self):
        self.client.force_authenticate(self.private_farmer.user)

        response = self.client.patch(
            reverse("profile"),
            {
                "is_public_profile": True,
                "farm_name": "Updated Farm",
                "role": "customer",
                "is_verified_farmer": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.private_farmer.refresh_from_db()
        self.assertTrue(self.private_farmer.is_public_profile)
        self.assertEqual(self.private_farmer.farm_name, "Updated Farm")
        self.assertEqual(self.private_farmer.role, "farmer")
        self.assertFalse(self.private_farmer.is_verified_farmer)

    def test_customer_cannot_change_profile_visibility(self):
        self.customer.is_public_profile = False
        self.customer.save(update_fields=["is_public_profile"])
        self.client.force_authenticate(self.customer.user)

        response = self.client.patch(
            reverse("profile"),
            {"is_public_profile": True},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_public_profile)

    def test_farmer_can_upload_profile_picture_for_public_display(self):
        self.client.force_authenticate(self.public_farmer.user)

        response = self.client.patch(
            reverse("profile"),
            {"profile_picture": self.profile_picture_upload()},
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("/media/profile_pictures/", response.data["profile_picture"])
        self.public_farmer.refresh_from_db()
        self.assertTrue(self.public_farmer.profile_picture.storage.exists(
            self.public_farmer.profile_picture.name
        ))
        original_picture_name = self.public_farmer.profile_picture.name

        replacement_response = self.client.patch(
            reverse("profile"),
            {
                "profile_picture": self.profile_picture_upload(
                    name="replacement.png"
                )
            },
            format="multipart",
        )
        self.assertEqual(replacement_response.status_code, 200)
        self.public_farmer.refresh_from_db()
        self.assertNotEqual(
            self.public_farmer.profile_picture.name,
            original_picture_name,
        )
        self.assertFalse(
            self.public_farmer.profile_picture.storage.exists(
                original_picture_name
            )
        )

        public_response = self.client.get(
            reverse(
                "public-farmer-detail",
                kwargs={"pk": self.public_farmer.pk},
            )
        )
        self.assertEqual(public_response.status_code, 200)
        self.assertIn(
            "/media/profile_pictures/",
            public_response.data["profile_picture"],
        )
    def test_profile_picture_rejects_invalid_image_and_oversized_file(self):
        self.client.force_authenticate(self.public_farmer.user)
        uploads = (
            SimpleUploadedFile(
                "not-an-image.jpg",
                b"not an image",
                content_type="image/jpeg",
            ),
            SimpleUploadedFile(
                "too-large.png",
                b"x" * (MAX_PROFILE_PICTURE_SIZE + 1),
                content_type="image/png",
            ),
        )

        for upload in uploads:
            with self.subTest(filename=upload.name):
                response = self.client.patch(
                    reverse("profile"),
                    {"profile_picture": upload},
                    format="multipart",
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("profile_picture", response.data)

        with self.assertRaises(ValidationError):
            validate_profile_picture(
                SimpleUploadedFile(
                    "too-large.png",
                    b"x" * (MAX_PROFILE_PICTURE_SIZE + 1),
                    content_type="image/png",
                )
            )

    def test_farmer_can_remove_profile_picture_and_file(self):
        self.client.force_authenticate(self.public_farmer.user)
        upload_response = self.client.patch(
            reverse("profile"),
            {"profile_picture": self.profile_picture_upload()},
            format="multipart",
        )
        self.assertEqual(upload_response.status_code, 200)
        self.public_farmer.refresh_from_db()
        picture_name = self.public_farmer.profile_picture.name

        response = self.client.patch(
            reverse("profile"),
            {"profile_picture": None},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.public_farmer.refresh_from_db()
        self.assertFalse(self.public_farmer.profile_picture)
        self.assertFalse(
            self.public_farmer.profile_picture.storage.exists(picture_name)
        )

    def test_farmer_can_update_mobile_and_uniqueness_is_preserved(self):
        self.client.force_authenticate(self.public_farmer.user)
        response = self.client.patch(
            reverse("profile"),
            {"mobile": "4444444444"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["mobile"], "4444444444")
        public_response = self.client.get(
            reverse(
                "public-farmer-detail",
                kwargs={"pk": self.public_farmer.pk},
            )
        )
        self.assertEqual(public_response.data["mobile"], "4444444444")

        duplicate_response = self.client.patch(
            reverse("profile"),
            {"mobile": self.private_farmer.mobile},
            format="json",
        )
        self.assertEqual(duplicate_response.status_code, 400)
        self.assertIn("mobile", duplicate_response.data)

    def test_customer_cannot_edit_farmer_profile_fields_or_picture(self):
        self.client.force_authenticate(self.customer.user)

        response = self.client.patch(
            reverse("profile"),
            {
                "farm_name": "Customer Farm",
                "profile_picture": self.profile_picture_upload(),
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.customer.farm_name, "")
        self.assertFalse(self.customer.profile_picture)

        response = self.client.patch(
            reverse(
                "public-farmer-detail",
                kwargs={"pk": self.public_farmer.pk},
            ),
            {"farm_name": "Changed Farm"},
            format="json",
        )
        self.assertEqual(response.status_code, 405)
        self.public_farmer.refresh_from_db()
        self.assertEqual(self.public_farmer.farm_name, "Sunrise Farm")


class LoginRoleTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff_user = user_model.objects.create_user(
            username="staff-login",
            password="test-password",
            is_staff=True,
        )
        self.farmer_user = user_model.objects.create_user(
            username="farmer-login",
            password="test-password",
        )
        UserProfile.objects.create(
            user=self.farmer_user,
            role="farmer",
            mobile="6666666666",
        )
        self.customer_user = user_model.objects.create_user(
            username="customer-login",
            password="test-password",
        )
        UserProfile.objects.create(
            user=self.customer_user,
            role="customer",
            mobile="7777777777",
        )
        self.client = APIClient()

    def login(self, username):
        return self.client.post(
            reverse("login"),
            {"username": username, "password": "test-password"},
            format="json",
        )

    def test_staff_user_without_profile_can_obtain_admin_token(self):
        response = self.login(self.staff_user.username)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["role"], "admin")
        self.assertTrue(response.data["token"])

    def test_farmer_and_customer_login_roles_remain_unchanged(self):
        farmer_response = self.login(self.farmer_user.username)
        customer_response = self.login(self.customer_user.username)

        self.assertEqual(farmer_response.status_code, 200)
        self.assertEqual(farmer_response.data["role"], "farmer")
        self.assertEqual(customer_response.status_code, 200)
        self.assertEqual(customer_response.data["role"], "customer")
