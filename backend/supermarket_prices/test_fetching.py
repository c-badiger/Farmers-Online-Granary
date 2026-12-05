from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from .models import Supermarket, SupermarketPrice, SupermarketPriceFetchRun
from .providers import (
    ADAPTERS,
    PROVIDERS,
    ProviderStatus,
    normalize_product_payload,
)


class RetailProviderTests(TestCase):
    def test_all_listed_retailers_are_manual_only_until_authorized(self):
        self.assertEqual(
            set(PROVIDERS),
            {"dmart", "reliance_smart", "bigbasket", "jiomart"},
        )
        self.assertFalse(ADAPTERS)
        for provider in PROVIDERS.values():
            with self.subTest(provider=provider.slug):
                self.assertEqual(
                    provider.status,
                    ProviderStatus.MANUAL_ONLY,
                )
                self.assertTrue(provider.status_reason)
                self.assertTrue(provider.evidence_urls)

    def test_normalizes_and_validates_retail_product_payloads(self):
        product = normalize_product_payload(
            {
                "product_name": "  Sona Masoori Rice ",
                "brand": "  Granary  ",
                "pack_size": "5",
                "pack_unit": "KG",
                "pack_price": "210.00",
            }
        )

        self.assertEqual(product.product_name, "Sona Masoori Rice")
        self.assertEqual(product.brand, "Granary")
        self.assertEqual(product.pack_size, Decimal("5"))
        self.assertEqual(product.pack_unit, SupermarketPrice.PackUnit.KG)
        self.assertEqual(product.pack_price, Decimal("210.00"))

        for invalid in (
            {"product_name": "Rice", "pack_size": "0", "pack_unit": "kg", "pack_price": "10"},
            {"product_name": "Rice", "pack_size": "1", "pack_unit": "litre", "pack_price": "10"},
            {"product_name": " ", "pack_size": "1", "pack_unit": "kg", "pack_price": "10"},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    normalize_product_payload(invalid)


class RetailPriceFetchAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            username="retail-admin",
            password="test-password",
            is_staff=True,
        )
        self.regular_user = user_model.objects.create_user(
            username="retail-user",
            password="test-password",
        )
        self.supermarket = Supermarket.objects.create(name="DMart")
        self.client = APIClient()

    def test_provider_catalog_requires_staff_authentication(self):
        url = reverse("retail-price-provider-list")

        self.assertEqual(
            self.client.get(url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post(
                reverse("retail-price-fetch"),
                {"provider": "dmart"},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.regular_user)
        self.assertEqual(
            self.client.get(url).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.post(
                reverse("retail-price-fetch"),
                {"provider": "dmart"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.admin)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 4)
        self.assertTrue(
            all(item["status"] == "manual_only" for item in response.data)
        )

    def test_manual_only_provider_fetch_is_audited_and_never_imports_prices(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            reverse("retail-price-fetch"),
            {
                "provider": "dmart",
                "product_name": "Rice",
                "pincode": "580001",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(response.data["provider_status"], "manual_only")
        self.assertIn("manually", response.data["message"])
        run = SupermarketPriceFetchRun.objects.get(
            pk=response.data["fetch_run_id"]
        )
        self.assertEqual(run.status, SupermarketPriceFetchRun.Status.FAILED)
        self.assertEqual(run.products_checked, 0)
        self.assertEqual(run.products_imported, 0)
        self.assertEqual(
            run.source_metadata["filters"],
            {"product_name": "Rice", "pincode": "580001"},
        )
        self.assertFalse(SupermarketPrice.objects.exists())

    def test_invalid_fetch_filters_are_rejected_before_a_run_is_created(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            reverse("retail-price-fetch"),
            {"provider": "dmart", "pincode": "123"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("pincode", response.data)
        self.assertFalse(SupermarketPriceFetchRun.objects.exists())

    def test_unsupported_provider_is_rejected_before_creating_a_run(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            reverse("retail-price-fetch"),
            {"provider": "unknown"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("provider", response.data)
        self.assertFalse(SupermarketPriceFetchRun.objects.exists())

    def test_missing_supermarket_is_reported_without_creating_catalog_data(self):
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(
            reverse("retail-price-fetch"),
            {"provider": "reliance_smart"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertIsNone(response.data["fetch_run_id"])
        self.assertIn("no fetch run was recorded", response.data["message"])
        self.assertEqual(Supermarket.objects.count(), 1)
        self.assertFalse(SupermarketPriceFetchRun.objects.exists())

    def test_fetch_management_command_records_failure(self):
        Supermarket.objects.create(name="BigBasket")
        with self.assertRaises(CommandError):
            call_command(
                "fetch_retail_prices",
                provider="bigbasket",
                product_name="Lentils",
                pincode="580001",
            )

        run = SupermarketPriceFetchRun.objects.get(
            supermarket__name="BigBasket",
        )
        self.assertEqual(run.status, SupermarketPriceFetchRun.Status.FAILED)
        self.assertEqual(run.source_metadata["filters"]["product_name"], "Lentils")
        self.assertEqual(run.source_metadata["filters"]["pincode"], "580001")
