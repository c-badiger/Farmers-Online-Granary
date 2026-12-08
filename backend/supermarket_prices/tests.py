from datetime import date, datetime, timedelta, timezone as datetime_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import UserProfile
from products.models import Product
from .models import (
    Supermarket,
    SupermarketPrice,
    SupermarketPriceFetchRun,
)


class SupermarketPriceModelTests(TestCase):
    def setUp(self):
        self.supermarket = Supermarket.objects.create(name="DMart")

    def make_price(self, **overrides):
        attributes = {
            "supermarket": self.supermarket,
            "product_name": "Rice",
            "pack_size": Decimal("5"),
            "pack_unit": SupermarketPrice.PackUnit.KG,
            "pack_price": Decimal("180.00"),
            "price_type": SupermarketPrice.PriceType.ONLINE,
            "date_checked": date(2026, 12, 1),
        }
        attributes.update(overrides)
        return SupermarketPrice(**attributes)

    def test_creates_supermarket(self):
        self.assertEqual(self.supermarket.name, "DMart")
        self.assertTrue(self.supermarket.is_active)

    def test_creates_supermarket_price(self):
        price = self.make_price()
        price.full_clean()
        price.save()

        self.assertEqual(price.supermarket, self.supermarket)
        self.assertEqual(price.normalized_price_per_kg, Decimal("36.00"))

    def test_normalizes_weight_based_prices_to_price_per_kg(self):
        examples = (
            (
                Decimal("5"),
                SupermarketPrice.PackUnit.KG,
                Decimal("180.00"),
                Decimal("36.00"),
            ),
            (
                Decimal("500"),
                SupermarketPrice.PackUnit.G,
                Decimal("30.00"),
                Decimal("60.00"),
            ),
            (
                Decimal("1"),
                SupermarketPrice.PackUnit.QUINTAL,
                Decimal("2500.00"),
                Decimal("25.00"),
            ),
        )

        for pack_size, pack_unit, pack_price, expected in examples:
            with self.subTest(pack_unit=pack_unit):
                price = self.make_price(
                    pack_size=pack_size,
                    pack_unit=pack_unit,
                    pack_price=pack_price,
                )
                self.assertEqual(price.normalized_price_per_kg, expected)

    def test_piece_based_product_has_no_normalized_price_per_kg(self):
        price = self.make_price(
            pack_size=Decimal("1"),
            pack_unit=SupermarketPrice.PackUnit.PIECE,
        )

        self.assertIsNone(price.normalized_price_per_kg)

    def test_rejects_zero_and_negative_pack_sizes_and_prices(self):
        invalid_values = (
            {"pack_size": Decimal("0")},
            {"pack_size": Decimal("-1")},
            {"pack_price": Decimal("0")},
            {"pack_price": Decimal("-1")},
        )

        for values in invalid_values:
            with self.subTest(values=values):
                price = self.make_price(**values)
                with self.assertRaises(ValidationError):
                    price.full_clean()

    def test_historical_price_records_are_kept_separately(self):
        older_price = self.make_price(
            date_checked=date(2026, 11, 1),
        )
        newer_price = self.make_price(
            date_checked=date(2026, 12, 1),
            pack_price=Decimal("175.00"),
        )
        older_price.save()
        newer_price.save()

        self.assertEqual(
            SupermarketPrice.objects.filter(
                supermarket=self.supermarket,
                product_name="Rice",
            ).count(),
            2,
        )
        self.assertNotEqual(older_price.pk, newer_price.pk)

    def test_location_fields_are_optional(self):
        price = self.make_price()
        price.full_clean()
        price.save()

        self.assertEqual(price.state, "")
        self.assertEqual(price.district, "")
        self.assertEqual(price.pincode, "")

    def test_existing_price_defaults_to_manual_with_optional_provenance(self):
        price = self.make_price()
        price.save()
        price.refresh_from_db()

        self.assertEqual(price.source_type, SupermarketPrice.SourceType.MANUAL)
        self.assertEqual(price.external_product_id, "")
        self.assertEqual(price.gtin, "")
        self.assertIsNone(price.observed_at)
        self.assertIsNone(price.retrieved_at)
        self.assertIsNone(price.matched_product_id)
        self.assertFalse(price.source_url_approved)

    def test_price_accepts_automatic_source_identifiers_and_timestamps(self):
        observed_at = timezone.now() - timedelta(minutes=5)
        retrieved_at = timezone.now()
        price = self.make_price(
            source_type=SupermarketPrice.SourceType.AUTOMATIC,
            external_product_id="retailer-123",
            gtin="01234567890123",
            pincode="580001",
            observed_at=observed_at,
            retrieved_at=retrieved_at,
        )
        price.save()
        price.refresh_from_db()

        self.assertEqual(price.source_type, SupermarketPrice.SourceType.AUTOMATIC)
        self.assertEqual(price.external_product_id, "retailer-123")
        self.assertEqual(price.gtin, "01234567890123")
        self.assertEqual(price.pincode, "580001")
        self.assertEqual(price.observed_at, observed_at)
        self.assertEqual(price.retrieved_at, retrieved_at)

    def test_freshness_classifies_observed_and_legacy_dates(self):
        as_of = datetime(2026, 12, 5, 12, tzinfo=datetime_timezone.utc)
        examples = (
            (
                {"observed_at": as_of - timedelta(hours=12)},
                SupermarketPrice.FreshnessStatus.CURRENT,
            ),
            (
                {"observed_at": as_of - timedelta(days=3)},
                SupermarketPrice.FreshnessStatus.STALE,
            ),
            (
                {"observed_at": as_of - timedelta(days=8)},
                SupermarketPrice.FreshnessStatus.EXPIRED,
            ),
            (
                {"date_checked": date(2026, 12, 5)},
                SupermarketPrice.FreshnessStatus.CURRENT,
            ),
            (
                {"date_checked": date(2026, 12, 2)},
                SupermarketPrice.FreshnessStatus.STALE,
            ),
        )

        for overrides, expected in examples:
            with self.subTest(overrides=overrides):
                price = self.make_price(**overrides)
                self.assertEqual(price.get_freshness_status(as_of), expected)

    def test_freshness_expires_old_or_missing_observation_dates(self):
        as_of = datetime(2026, 12, 5, 12, tzinfo=datetime_timezone.utc)
        expired = self.make_price(
            date_checked=date(2026, 12, 1),
            expires_at=date(2026, 12, 4),
        )
        missing_date = self.make_price(date_checked=None)

        self.assertEqual(
            expired.get_freshness_status(as_of),
            SupermarketPrice.FreshnessStatus.EXPIRED,
        )
        self.assertTrue(expired.is_active)
        self.assertEqual(
            missing_date.get_freshness_status(as_of),
            SupermarketPrice.FreshnessStatus.EXPIRED,
        )


class SupermarketPriceFetchRunTests(TestCase):
    def setUp(self):
        self.supermarket = Supermarket.objects.create(name="DMart")

    def test_fetch_run_statuses_and_counters(self):
        for status_value in SupermarketPriceFetchRun.Status.values:
            with self.subTest(status=status_value):
                run = SupermarketPriceFetchRun.objects.create(
                    supermarket=self.supermarket,
                    status=status_value,
                    products_checked=12,
                    products_imported=3,
                    products_updated=2,
                    products_skipped=7,
                    source_metadata={"provider": "authorized-feed"},
                )
                run.refresh_from_db()

                self.assertEqual(run.status, status_value)
                self.assertEqual(run.products_checked, 12)
                self.assertEqual(run.products_imported, 3)
                self.assertEqual(run.products_updated, 2)
                self.assertEqual(run.products_skipped, 7)
                self.assertIsNotNone(run.started_at)
                self.assertEqual(
                    run.source_metadata,
                    {"provider": "authorized-feed"},
                )

    def test_fetch_run_defaults_to_pending_with_zero_counters(self):
        run = SupermarketPriceFetchRun.objects.create(
            supermarket=self.supermarket,
        )

        self.assertEqual(run.status, SupermarketPriceFetchRun.Status.PENDING)
        self.assertIsNone(run.completed_at)
        self.assertEqual(run.products_checked, 0)
        self.assertEqual(run.products_imported, 0)
        self.assertEqual(run.products_updated, 0)
        self.assertEqual(run.products_skipped, 0)


class SupermarketPriceAdminAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin_user = user_model.objects.create_user(
            username="catalog-admin",
            password="test-password",
            is_staff=True,
        )
        self.farmer_user = user_model.objects.create_user(
            username="catalog-farmer",
            password="test-password",
        )
        self.farmer = UserProfile.objects.create(
            user=self.farmer_user,
            role="farmer",
            mobile="5551111111",
        )
        self.customer_user = user_model.objects.create_user(
            username="catalog-customer",
            password="test-password",
        )
        self.customer = UserProfile.objects.create(
            user=self.customer_user,
            role="customer",
            mobile="5552222222",
        )
        self.supermarket = Supermarket.objects.create(
            name="DMart",
            website="https://dmart.example",
        )
        self.price = SupermarketPrice.objects.create(
            supermarket=self.supermarket,
            product_name="Rice",
            pack_size=Decimal("5"),
            pack_unit=SupermarketPrice.PackUnit.KG,
            pack_price=Decimal("180.00"),
            price_type=SupermarketPrice.PriceType.ONLINE,
            state="Karnataka",
            district="Dharwad",
            date_checked=date(2026, 12, 1),
        )
        self.client = APIClient()

    def authenticate_as(self, user):
        self.client.force_authenticate(user=user)

    def test_unauthenticated_requests_receive_401(self):
        for url in (
            reverse("supermarket-list"),
            reverse("price-list"),
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_farmer_and_customer_requests_are_forbidden(self):
        for user in (self.farmer_user, self.customer_user):
            with self.subTest(role=user.profile.role):
                self.authenticate_as(user)
                response = self.client.get(reverse("supermarket-list"))
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_admin_can_list_supermarkets_and_prices(self):
        self.authenticate_as(self.admin_user)

        supermarkets_response = self.client.get(reverse("supermarket-list"))
        prices_response = self.client.get(reverse("price-list"))

        self.assertEqual(supermarkets_response.status_code, status.HTTP_200_OK)
        self.assertEqual(supermarkets_response.data[0]["name"], "DMart")
        self.assertEqual(prices_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(prices_response.data), 1)
        self.assertEqual(prices_response.data[0]["product_name"], "Rice")
        self.assertEqual(
            prices_response.data[0]["normalized_price_per_kg"],
            "36.00",
        )

    def test_admin_can_create_and_patch_supermarket(self):
        self.authenticate_as(self.admin_user)
        create_response = self.client.post(
            reverse("supermarket-list"),
            {"name": "Reliance Smart", "website": "https://reliance.example"},
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        created_id = create_response.data["id"]
        patch_response = self.client.patch(
            reverse("supermarket-detail", args=[created_id]),
            {"name": "Reliance Smart Store", "is_active": False},
            format="json",
        )

        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_response.data["name"], "Reliance Smart Store")
        self.assertFalse(patch_response.data["is_active"])

    def test_duplicate_supermarket_name_is_rejected(self):
        self.authenticate_as(self.admin_user)

        response = self.client.post(
            reverse("supermarket-list"),
            {"name": self.supermarket.name},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)

    def test_admin_can_create_and_update_price_record(self):
        self.authenticate_as(self.admin_user)
        create_response = self.client.post(
            reverse("price-list"),
            {
                "supermarket": self.supermarket.pk,
                "product_name": "Wheat Flour",
                "pack_size": "2",
                "pack_unit": "kg",
                "pack_price": "100.00",
                "normalized_price_per_kg": "1.00",
                "price_type": "online",
                "date_checked": "2026-12-03",
                "state": "  karnataka ",
                "district": "  dharwad ",
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["state"], "Karnataka")
        self.assertEqual(create_response.data["district"], "Dharwad")
        self.assertEqual(
            create_response.data["source_type"],
            SupermarketPrice.SourceType.MANUAL,
        )
        self.assertIsNone(create_response.data["observed_at"])
        self.assertIsNone(create_response.data["retrieved_at"])
        self.assertEqual(
            create_response.data["normalized_price_per_kg"],
            "50.00",
        )
        self.assertNotEqual(
            create_response.data["normalized_price_per_kg"],
            "1.00",
        )

        patch_response = self.client.patch(
            reverse("price-detail", args=[create_response.data["id"]]),
            {"pack_price": "80.00"},
            format="json",
        )
        self.assertEqual(patch_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            patch_response.data["normalized_price_per_kg"],
            "40.00",
        )

    def test_price_updates_normalize_location_fields(self):
        self.authenticate_as(self.admin_user)

        response = self.client.patch(
            reverse("price-detail", args=[self.price.pk]),
            {"state": "  kArNaTaKa ", "district": "  dHaRwAd  "},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["state"], "Karnataka")
        self.assertEqual(response.data["district"], "Dharwad")

    def test_deactivation_preserves_historical_price_record(self):
        self.authenticate_as(self.admin_user)

        response = self.client.patch(
            reverse("price-detail", args=[self.price.pk]),
            {"is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["is_active"])
        self.assertTrue(
            SupermarketPrice.objects.filter(pk=self.price.pk).exists()
        )
        self.assertEqual(
            self.client.delete(
                reverse("price-detail", args=[self.price.pk])
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_price_list_supports_product_and_location_filters(self):
        self.authenticate_as(self.admin_user)
        SupermarketPrice.objects.create(
            supermarket=self.supermarket,
            product_name="Brown Rice",
            pack_size=Decimal("1"),
            pack_unit=SupermarketPrice.PackUnit.KG,
            pack_price=Decimal("75.00"),
            price_type=SupermarketPrice.PriceType.PHYSICAL_STORE,
            state="Karnataka",
            district="Dharwad",
            date_checked=date(2026, 12, 2),
            is_active=False,
        )

        response = self.client.get(
            reverse("price-list"),
            {
                "supermarket": self.supermarket.pk,
                "product_name": "brown",
                "state": "karnataka",
                "district": "dharwad",
                "price_type": "physical_store",
                "is_active": "false",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["product_name"], "Brown Rice")
        self.assertFalse(response.data[0]["is_active"])

    def test_invalid_price_fields_and_filters_are_rejected(self):
        self.authenticate_as(self.admin_user)
        invalid_payloads = (
            {"pack_size": "0"},
            {"pack_size": "-1"},
            {"pack_price": "0"},
            {"pack_price": "-1"},
            {"source_url": "not-a-url"},
            {"source_type": "unsupported"},
            {"date_checked": "not-a-date"},
        )
        required_payload = {
            "supermarket": self.supermarket.pk,
            "product_name": "Test",
            "pack_size": "1",
            "pack_unit": "kg",
            "pack_price": "10",
            "price_type": "online",
            "date_checked": "2026-12-03",
        }

        for invalid in invalid_payloads:
            with self.subTest(invalid=invalid):
                response = self.client.post(
                    reverse("price-list"),
                    {**required_payload, **invalid},
                    format="json",
                )
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

        filter_response = self.client.get(
            reverse("price-list"),
            {"is_active": "maybe"},
        )
        self.assertEqual(
            filter_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_active_price_cannot_be_created_for_inactive_supermarket(self):
        self.authenticate_as(self.admin_user)
        inactive_supermarket = Supermarket.objects.create(
            name="Inactive Retailer",
            is_active=False,
        )

        response = self.client.post(
            reverse("price-list"),
            {
                "supermarket": inactive_supermarket.pk,
                "product_name": "Rice",
                "pack_size": "1",
                "pack_unit": "kg",
                "pack_price": "20.00",
                "price_type": "online",
                "date_checked": "2026-12-03",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("supermarket", response.data)

    def test_inactive_price_can_be_created_for_inactive_supermarket(self):
        self.authenticate_as(self.admin_user)
        inactive_supermarket = Supermarket.objects.create(
            name="Inactive Retailer",
            is_active=False,
        )

        response = self.client.post(
            reverse("price-list"),
            {
                "supermarket": inactive_supermarket.pk,
                "product_name": "Rice",
                "pack_size": "1",
                "pack_unit": "kg",
                "pack_price": "20.00",
                "price_type": "online",
                "date_checked": "2026-12-03",
                "is_active": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(response.data["is_active"])


class PublicSupermarketPriceAPITests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        seller_user = user_model.objects.create_user(
            username="public-price-seller",
            password="test-password",
        )
        seller = UserProfile.objects.create(
            user=seller_user,
            role="farmer",
            mobile="5553333333",
        )
        self.product = Product.objects.create(
            seller=seller,
            name="Sona Masoori Rice",
            category="cereals",
            price=Decimal("70.00"),
            quantity=Decimal("10.00"),
            unit="kg",
        )
        self.other_product = Product.objects.create(
            seller=seller,
            name="Toor Dal",
            category="pulses",
            price=Decimal("120.00"),
            quantity=Decimal("5.00"),
            unit="kg",
        )
        self.supermarket = Supermarket.objects.create(
            name="DMart",
            website="https://dmart.example",
        )
        self.client = APIClient()
        self.url = reverse("public-supermarket-price-list")
        self.now = timezone.now()

    def make_price(self, **overrides):
        attributes = {
            "supermarket": self.supermarket,
            "matched_product": self.product,
            "product_name": "Sona Masoori Rice",
            "brand": "Granary",
            "variety": "Premium",
            "pack_size": Decimal("1.250"),
            "pack_unit": SupermarketPrice.PackUnit.KG,
            "pack_price": Decimal("75.50"),
            "price_type": SupermarketPrice.PriceType.ONLINE,
            "state": "Karnataka",
            "district": "Dharwad",
            "pincode": "580001",
            "source_url": "https://dmart.example/rice",
            "date_checked": timezone.localdate(),
            "observed_at": self.now - timedelta(hours=1),
            "retrieved_at": self.now,
        }
        attributes.update(overrides)
        return SupermarketPrice.objects.create(**attributes)

    def get_prices(self, **query_params):
        return self.client.get(
            self.url,
            {"product_id": self.product.pk, **query_params},
        )

    def test_public_get_succeeds_without_authentication(self):
        price = self.make_price()

        response = self.client.get(
            self.url,
            {"product_id": self.product.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["product"],
            {
                "id": self.product.pk,
                "name": "Sona Masoori Rice",
                "unit": "kg",
            },
        )
        self.assertEqual(response.data["match_status"], "matched")
        self.assertEqual(response.data["result_count"], 1)
        self.assertEqual(
            response.data["prices"][0]["product_name"],
            price.product_name,
        )
        self.assertEqual(response.data["prices"][0]["id"], price.pk)

    def test_public_endpoint_rejects_non_get_methods(self):
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    self.url,
                    {"product_id": self.product.pk},
                    format="json",
                )
                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                )

    def test_product_id_is_required_positive_and_existing(self):
        invalid_queries = (
            {},
            {"product_id": "invalid"},
            {"product_id": "0"},
            {"product_id": "-1"},
        )
        for query_params in invalid_queries:
            with self.subTest(query_params=query_params):
                response = self.client.get(self.url, query_params)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

        missing_product_response = self.client.get(
            self.url,
            {"product_id": self.other_product.pk + 1000},
        )
        self.assertEqual(
            missing_product_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_only_explicitly_matched_records_are_returned(self):
        matched = self.make_price()
        self.make_price(
            product_name="Unmatched listing",
            matched_product=None,
        )
        self.make_price(
            product_name="Another product",
            matched_product=self.other_product,
        )

        response = self.get_prices()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["result_count"], 1)
        self.assertEqual(response.data["record_counts"]["matched"], 1)
        self.assertEqual(
            response.data["prices"][0]["product_name"],
            matched.product_name,
        )

    def test_product_deletion_preserves_price_and_clears_match(self):
        price = self.make_price()
        product_id = self.product.pk

        self.product.delete()
        price.refresh_from_db()

        self.assertFalse(Product.objects.filter(pk=product_id).exists())
        self.assertTrue(SupermarketPrice.objects.filter(pk=price.pk).exists())
        self.assertIsNone(price.matched_product_id)

    def test_inactive_and_expired_records_are_excluded(self):
        current = self.make_price()
        self.make_price(is_active=False)
        self.make_price(
            observed_at=self.now - timedelta(days=8),
            date_checked=timezone.localdate() - timedelta(days=8),
        )
        self.make_price(
            expires_at=timezone.localdate() - timedelta(days=1),
        )

        response = self.get_prices()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["result_count"], 1)
        self.assertEqual(
            response.data["record_counts"],
            {
                "matched": 4,
                "active": 3,
                "location_matched": 3,
                "filtered": 3,
                "expired": 2,
                "eligible": 1,
            },
        )
        self.assertEqual(
            response.data["prices"][0]["product_name"],
            current.product_name,
        )

    def test_current_stale_and_manual_source_labels_are_returned(self):
        current = self.make_price(product_name="Current rice")
        stale = self.make_price(
            product_name="Stale rice",
            observed_at=self.now - timedelta(days=3),
            date_checked=timezone.localdate() - timedelta(days=3),
        )
        automatic = self.make_price(
            product_name="Automatically sourced rice",
            source_type=SupermarketPrice.SourceType.AUTOMATIC,
        )

        response = self.get_prices()
        prices_by_name = {
            item["product_name"]: item for item in response.data["prices"]
        }

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            prices_by_name[current.product_name]["freshness_status"],
            SupermarketPrice.FreshnessStatus.CURRENT,
        )
        self.assertEqual(
            prices_by_name[stale.product_name]["freshness_status"],
            SupermarketPrice.FreshnessStatus.STALE,
        )
        self.assertEqual(prices_by_name[current.product_name]["source_type"], "manual")
        self.assertEqual(
            prices_by_name[automatic.product_name]["source_type"],
            "automatic",
        )

    def test_district_pincode_and_price_type_filters_remain_exact(self):
        expected = self.make_price()
        self.make_price(state="Maharashtra")
        self.make_price(district="Belagavi")
        self.make_price(pincode="580002")
        self.make_price(price_type=SupermarketPrice.PriceType.PHYSICAL_STORE)

        response = self.get_prices(
            state="Karnataka",
            district="Dharwad",
            pincode="580001",
            price_type="online",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["result_count"], 1)
        self.assertEqual(
            response.data["prices"][0]["product_name"],
            expected.product_name,
        )
        self.assertEqual(
            self.get_prices(state="karnataka").data["result_count"],
            4,
        )

    def test_state_filter_is_case_insensitive_for_stored_values(self):
        uppercase = self.make_price(
            product_name="Uppercase state",
            state="Karnataka",
        )
        lowercase = self.make_price(
            product_name="Lowercase state",
            state="karnataka",
        )

        for requested_state in ("Karnataka", "karnataka"):
            with self.subTest(requested_state=requested_state):
                response = self.get_prices(state=requested_state)

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["result_count"], 2)
                self.assertEqual(
                    {item["id"] for item in response.data["prices"]},
                    {uppercase.pk, lowercase.pk},
                )

    def test_district_filter_is_case_insensitive_but_exact(self):
        matching = self.make_price(product_name="Dharwad match")
        nonmatching = self.make_price(
            product_name="Dharwad Rural",
            district="Dharwad Rural",
        )

        response = self.get_prices(district="dharwad")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["result_count"], 1)
        self.assertEqual(response.data["prices"][0]["id"], matching.pk)
        self.assertNotEqual(response.data["prices"][0]["id"], nonmatching.pk)

    def test_response_counts_report_records_excluded_by_location(self):
        self.make_price(state="Karnataka")
        self.make_price(state="Maharashtra")

        response = self.get_prices(state="Goa")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["record_counts"],
            {
                "matched": 2,
                "active": 2,
                "location_matched": 0,
                "filtered": 0,
                "expired": 0,
                "eligible": 0,
            },
        )

    def test_invalid_location_and_price_type_filters_are_rejected(self):
        for query_params in (
            {"pincode": "58001"},
            {"price_type": "curbside"},
        ):
            with self.subTest(query_params=query_params):
                response = self.get_prices(**query_params)
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

    def test_unfiltered_response_does_not_claim_customer_location(self):
        self.make_price()

        response = self.get_prices()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["applied_filters"],
            {
                "state": None,
                "district": None,
                "pincode": None,
                "price_type": None,
            },
        )
        price_data = response.data["prices"][0]
        self.assertEqual(price_data["state"], "Karnataka")
        self.assertEqual(price_data["district"], "Dharwad")
        self.assertEqual(price_data["pincode"], "580001")
        self.assertNotIn("customer_location", response.data)

    def test_missing_observation_and_retrieval_timestamps_are_not_fabricated(self):
        self.make_price(observed_at=None, retrieved_at=None)

        response = self.get_prices()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["prices"][0]["observed_at"])
        self.assertIsNone(response.data["prices"][0]["retrieved_at"])

    def test_decimal_values_and_piece_based_normalized_price(self):
        weight_price = self.make_price()
        piece_price = self.make_price(
            product_name="Rice packet",
            pack_size=Decimal("1"),
            pack_unit=SupermarketPrice.PackUnit.PIECE,
            pack_price=Decimal("12.34"),
        )

        response = self.get_prices()
        prices_by_name = {
            item["product_name"]: item for item in response.data["prices"]
        }
        weighted_data = prices_by_name[weight_price.product_name]
        piece_data = prices_by_name[piece_price.product_name]

        self.assertEqual(weighted_data["pack_size"], "1.250")
        self.assertEqual(weighted_data["pack_price"], "75.50")
        self.assertEqual(weighted_data["normalized_price_per_kg"], "60.40")
        self.assertEqual(piece_data["pack_size"], "1.000")
        self.assertIsNone(piece_data["normalized_price_per_kg"])

    def test_match_status_is_unmatched_without_an_explicit_link(self):
        response = self.client.get(
            self.url,
            {"product_id": self.other_product.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["match_status"], "unmatched")
        self.assertEqual(response.data["result_count"], 0)

    def test_public_response_omits_internal_and_administrative_fields(self):
        price = self.make_price(
            external_product_id="internal-retailer-id",
            gtin="01234567890123",
            source_url_approved=True,
        )

        response = self.get_prices()
        price_data = response.data["prices"][0]

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(price_data["id"], price.pk)
        for field in (
            "external_product_id",
            "gtin",
            "is_active",
            "source_metadata",
            "error_summary",
            "created_at",
            "updated_at",
            "source_url_approved",
        ):
            self.assertNotIn(field, price_data)

    def test_only_approved_source_urls_are_exposed_publicly(self):
        unapproved = self.make_price(product_name="Unapproved source")
        approved = self.make_price(
            product_name="Approved source",
            source_url_approved=True,
        )

        response = self.get_prices()
        prices_by_name = {
            item["product_name"]: item for item in response.data["prices"]
        }

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(prices_by_name[unapproved.product_name]["source_url"])
        self.assertEqual(
            prices_by_name[approved.product_name]["source_url"],
            "https://dmart.example/rice",
        )

    def test_staff_can_assign_matched_product_and_private_api_stays_staff_only(self):
        user_model = get_user_model()
        admin = user_model.objects.create_user(
            username="public-price-admin",
            password="test-password",
            is_staff=True,
        )
        price = self.make_price(matched_product=None)

        private_response = self.client.get(reverse("price-list"))
        self.assertEqual(
            private_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.force_authenticate(user=admin)
        update_response = self.client.patch(
            reverse("price-detail", args=[price.pk]),
            {"matched_product": self.product.pk},
            format="json",
        )

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["matched_product"], self.product.pk)

