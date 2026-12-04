from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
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

    def test_public_listing_excludes_private_profiles_and_customers(self):
        response = self.client.get(reverse("public-farmer-list"))

        self.assertEqual(response.status_code, 200)
        profile_ids = [item["id"] for item in response.data]
        self.assertEqual(profile_ids, [self.public_farmer.pk])
        self.assertNotIn(self.private_farmer.pk, profile_ids)
        self.assertNotIn(self.customer.pk, profile_ids)
        for item in response.data:
            self.assertNotIn("mobile", item)
            self.assertNotIn("email", item)
            self.assertNotIn("password", item)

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
        self.assertTrue(response.data["is_verified_farmer"])
        self.assertTrue(response.data["is_public_profile"])
        for private_field in (
            "mobile",
            "email",
            "password",
            "user",
            "preferred_language",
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
