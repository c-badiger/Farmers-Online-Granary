from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import UserProfile
from rest_framework.test import APIClient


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
