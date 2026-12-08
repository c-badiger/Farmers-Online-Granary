import hashlib
import hmac
import json
import os
import subprocess
import sys
import threading
import uuid
from decimal import Decimal
from unittest.mock import patch
from pathlib import Path

from django.contrib.auth.models import User
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command, CommandError
from django.db import IntegrityError, close_old_connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import UserProfile
from products.models import Product

from .models import (
    Order,
    OrderItem,
    PaymentAttempt,
    PaymentRefund,
    PaymentWebhookEvent,
)
from .payment_services import (
    RazorpayProviderError,
    amount_to_minor_units,
    get_razorpay_configuration,
    process_razorpay_webhook,
)
from .serializers import OrderSerializer, PaymentAttemptSerializer


class PaymentModelTests(TestCase):
    def setUp(self):
        self.buyer = self.create_profile("buyer", "customer", "1111111111")
        self.farmer = self.create_profile("farmer", "farmer", "2222222222")
        self.order = Order.objects.create(buyer=self.buyer)

    def create_profile(self, username, role, mobile):
        user = User.objects.create_user(username=username, password="unused")
        return UserProfile.objects.create(user=user, role=role, mobile=mobile)

    def create_attempt(self, **kwargs):
        defaults = {
            "order": self.order,
            "amount_minor": 1250,
            "idempotency_key": uuid.uuid4(),
        }
        defaults.update(kwargs)
        return PaymentAttempt.objects.create(**defaults)

    def test_order_checkout_idempotency_key_is_unique_per_buyer(self):
        key = uuid.uuid4()
        Order.objects.create(
            buyer=self.buyer,
            checkout_idempotency_key=key,
            checkout_request_hash="a" * 64,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Order.objects.create(
                    buyer=self.buyer,
                    checkout_idempotency_key=key,
                    checkout_request_hash="b" * 64,
                )

        other_buyer = self.create_profile(
            "other-buyer", "customer", "3333333333"
        )
        Order.objects.create(
            buyer=other_buyer,
            checkout_idempotency_key=key,
            checkout_request_hash="a" * 64,
        )

    def test_payment_attempt_idempotency_key_is_unique_per_order(self):
        key = uuid.uuid4()
        self.create_attempt(idempotency_key=key)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_attempt(idempotency_key=key)

        other_order = Order.objects.create(buyer=self.buyer)
        PaymentAttempt.objects.create(
            order=other_order,
            amount_minor=1250,
            idempotency_key=key,
        )

    def test_only_one_active_payment_attempt_is_allowed_per_order(self):
        attempt = self.create_attempt(status=PaymentAttempt.Status.PENDING)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_attempt(
                    status=PaymentAttempt.Status.CREATED,
                )

        attempt.status = PaymentAttempt.Status.FAILED
        attempt.save(update_fields=["status"])
        retry = self.create_attempt(status=PaymentAttempt.Status.CREATED)
        self.assertNotEqual(attempt.pk, retry.pk)

    def test_provider_identifiers_and_webhook_events_are_unique(self):
        self.create_attempt(
            provider_order_id="provider-order-1",
            status=PaymentAttempt.Status.FAILED,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_attempt(
                    provider_order_id="provider-order-1",
                    status=PaymentAttempt.Status.FAILED,
                )

        self.create_attempt(
            provider_payment_id="provider-payment-1",
            status=PaymentAttempt.Status.FAILED,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_attempt(
                    provider_payment_id="provider-payment-1",
                    status=PaymentAttempt.Status.FAILED,
                )

        event = {
            "provider_event_id": "event-1",
            "event_type": "payment.captured",
            "payload_sha256": "c" * 64,
        }
        PaymentWebhookEvent.objects.create(**event)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PaymentWebhookEvent.objects.create(**event)

    def test_payment_attempt_rejects_zero_amount(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_attempt(amount_minor=0)


class PaymentSerializerSecurityTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(username="buyer", password="unused")
        buyer = UserProfile.objects.create(
            user=user,
            role="customer",
            mobile="1111111111",
        )
        self.order = Order.objects.create(
            buyer=buyer,
            payment_method="cod",
            payment_status="pending",
            total_amount=Decimal("25.00"),
        )
        self.attempt = PaymentAttempt.objects.create(
            order=self.order,
            amount_minor=2500,
            idempotency_key=uuid.uuid4(),
            provider_order_id="provider-order-safe",
        )

    def test_order_serializer_ignores_client_payment_fields(self):
        serializer = OrderSerializer(
            instance=self.order,
            data={
                "payment_method": "upi",
                "payment_status": "paid",
                "total_amount": "0.01",
                "status": "completed",
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        self.order.refresh_from_db()

        self.assertEqual(self.order.payment_method, "cod")
        self.assertEqual(self.order.payment_status, "pending")
        self.assertEqual(self.order.total_amount, Decimal("25.00"))
        self.assertEqual(self.order.status, "pending")

    def test_payment_attempt_serializer_is_read_only(self):
        serializer = PaymentAttemptSerializer(
            instance=self.attempt,
            data={
                "gateway": "razorpay",
                "provider_order_id": "attacker-order",
                "provider_payment_id": "attacker-payment",
                "amount_minor": 1,
                "currency": "USD",
                "status": "captured",
                "idempotency_key": str(uuid.uuid4()),
            },
            partial=True,
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        self.attempt.refresh_from_db()

        self.assertEqual(self.attempt.provider_order_id, "provider-order-safe")
        self.assertIsNone(self.attempt.provider_payment_id)
        self.assertEqual(self.attempt.amount_minor, 2500)
        self.assertEqual(self.attempt.currency, "INR")
        self.assertEqual(self.attempt.status, PaymentAttempt.Status.CREATED)


class PaymentServiceFoundationTests(TestCase):
    @override_settings(
        RAZORPAY_ENVIRONMENT="test",
        RAZORPAY_KEY_ID="test-key-id",
        RAZORPAY_KEY_SECRET="test-key-secret",
        RAZORPAY_WEBHOOK_SECRET="test-webhook-secret",
    )
    def test_test_configuration_is_loaded_without_exposing_secrets_in_repr(self):
        configuration = get_razorpay_configuration()

        self.assertEqual(configuration.key_id, "test-key-id")
        self.assertNotIn("test-key-secret", repr(configuration))
        self.assertNotIn("test-webhook-secret", repr(configuration))

    @override_settings(
        RAZORPAY_ENVIRONMENT="test",
        RAZORPAY_KEY_ID="",
        RAZORPAY_KEY_SECRET="",
        RAZORPAY_WEBHOOK_SECRET="",
    )
    def test_missing_credentials_fail_explicitly(self):
        with self.assertRaises(ImproperlyConfigured):
            get_razorpay_configuration()

    @override_settings(
        RAZORPAY_ENVIRONMENT="live",
        RAZORPAY_KEY_ID="key-id",
        RAZORPAY_KEY_SECRET="key-secret",
        RAZORPAY_WEBHOOK_SECRET="webhook-secret",
    )
    def test_live_mode_is_not_enabled_by_this_foundation(self):
        with self.assertRaises(ImproperlyConfigured):
            get_razorpay_configuration()

    def test_amount_is_converted_to_integer_paise(self):
        self.assertEqual(amount_to_minor_units(Decimal("125.40")), 12540)

    def test_amount_conversion_rejects_invalid_currency_or_precision(self):
        with self.assertRaises(ValueError):
            amount_to_minor_units("10.00", currency="USD")

        with self.assertRaises(ValueError):
            amount_to_minor_units("10.001")


class DeploymentSettingsTests(TestCase):
    settings_directory = Path(__file__).resolve().parents[1]

    def run_settings_import(self, overrides=None, use_manage=False):
        environment = os.environ.copy()
        for name in (
            "DJANGO_DEBUG",
            "DJANGO_ALLOWED_HOSTS",
            "DJANGO_SECRET_KEY",
        ):
            environment.pop(name, None)
        environment.update(overrides or {})
        script = (
            "from config import settings; "
            "print(str(settings.DEBUG) + '|' + ','.join(settings.ALLOWED_HOSTS))"
        )
        command = (
            [sys.executable, "manage.py", "shell", "-c", script]
            if use_manage
            else [sys.executable, "-c", script]
        )
        return subprocess.run(
            command,
            cwd=self.settings_directory,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_local_defaults_preserve_localhost_development(self):
        result = self.run_settings_import(use_manage=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            next(
                line
                for line in result.stdout.splitlines()
                if line.startswith("True|")
            ),
            "True|localhost,127.0.0.1,[::1]",
        )

    def test_production_requires_explicit_hosts_and_secret_key(self):
        missing_debug = self.run_settings_import()
        missing_hosts = self.run_settings_import(
            {
                "DJANGO_DEBUG": "false",
                "DJANGO_SECRET_KEY": "test-deployment-key",
            }
        )
        missing_secret = self.run_settings_import(
            {
                "DJANGO_DEBUG": "false",
                "DJANGO_ALLOWED_HOSTS": "api.example.com",
            }
        )
        wildcard_hosts = self.run_settings_import(
            {
                "DJANGO_DEBUG": "false",
                "DJANGO_ALLOWED_HOSTS": "*",
                "DJANGO_SECRET_KEY": "test-deployment-key",
            }
        )
        configured = self.run_settings_import(
            {
                "DJANGO_DEBUG": "false",
                "DJANGO_ALLOWED_HOSTS": "api.example.com, admin.example.com",
                "DJANGO_SECRET_KEY": "test-deployment-key",
            }
        )

        self.assertNotEqual(missing_debug.returncode, 0)
        self.assertIn("DJANGO_DEBUG", missing_debug.stderr)
        self.assertNotEqual(missing_hosts.returncode, 0)
        self.assertIn("DJANGO_ALLOWED_HOSTS", missing_hosts.stderr)
        self.assertNotEqual(missing_secret.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", missing_secret.stderr)
        self.assertNotEqual(wildcard_hosts.returncode, 0)
        self.assertIn("must not use a wildcard", wildcard_hosts.stderr)
        self.assertEqual(configured.returncode, 0, configured.stderr)
        self.assertEqual(
            configured.stdout.strip(),
            "False|api.example.com,admin.example.com",
        )
        self.assertNotIn("test-deployment-key", configured.stdout)


class OrderPaymentSafetyTests(TestCase):
    def setUp(self):
        self.customer = self.create_profile(
            "customer", "customer", "1111111111"
        )
        self.farmer = self.create_profile("farmer", "farmer", "2222222222")
        self.product = Product.objects.create(
            seller=self.farmer,
            name="Ragi",
            category="millets",
            price=Decimal("10.00"),
            quantity=Decimal("6.00"),
            unit="kg",
        )
        self.order = Order.objects.create(
            buyer=self.customer,
            payment_method="upi",
            payment_status="pending",
        )
        self.item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            seller=self.farmer,
            quantity=Decimal("2.00"),
            unit_price=Decimal("10.00"),
        )
        PaymentAttempt.objects.create(
            order=self.order,
            amount_minor=2000,
            status=PaymentAttempt.Status.CAPTURED,
            idempotency_key=uuid.uuid4(),
        )
        self.client = APIClient()

    def create_profile(self, username, role, mobile):
        user = User.objects.create_user(username=username, password="unused")
        return UserProfile.objects.create(user=user, role=role, mobile=mobile)

    def test_customer_cannot_cancel_captured_payment_order_or_restore_stock(self):
        self.client.force_authenticate(user=self.customer.user)

        response = self.client.patch(
            reverse("customer-cancel-order", args=[self.order.pk]),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.order.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("6.00"))
        self.assertEqual(self.order.status, "pending")
        self.assertEqual(self.item.status, "pending")

    def test_customer_order_history_exposes_seller_profile_id_and_name(self):
        self.client.force_authenticate(user=self.customer.user)

        response = self.client.get(reverse("customer-orders"))

        self.assertEqual(response.status_code, 200)
        item = response.data[0]["items"][0]
        self.assertEqual(item["seller"], self.farmer.pk)
        self.assertEqual(item["seller_profile_id"], self.farmer.pk)
        self.assertEqual(item["farmer_name"], self.farmer.user.username)
        self.assertEqual(item["seller_name"], self.farmer.user.username)

    def test_farmer_cannot_reject_captured_payment_order_or_restore_stock(self):
        self.client.force_authenticate(user=self.farmer.user)

        response = self.client.patch(
            reverse("farmer-order-status", args=[self.item.pk]),
            {"status": "rejected"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("6.00"))
        self.assertEqual(self.item.status, "pending")

    def test_pending_payment_blocks_cancellation_and_rejection_stock_restoration(self):
        attempt = self.order.payment_attempts.get()
        attempt.status = PaymentAttempt.Status.PENDING
        attempt.save(update_fields=["status"])
        self.order.payment_status = "pending"
        self.order.save(update_fields=["payment_status"])

        self.client.force_authenticate(user=self.customer.user)
        cancellation = self.client.patch(
            reverse("customer-cancel-order", args=[self.order.pk]),
            {},
            format="json",
        )
        self.client.force_authenticate(user=self.farmer.user)
        rejection = self.client.patch(
            reverse("farmer-order-status", args=[self.item.pk]),
            {"status": "rejected"},
            format="json",
        )

        self.assertEqual(cancellation.status_code, 400)
        self.assertEqual(rejection.status_code, 400)
        self.product.refresh_from_db()
        self.order.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("6.00"))
        self.assertEqual(self.order.status, "pending")
        self.assertEqual(self.item.status, "pending")

    def test_cod_cancellation_still_restores_stock(self):
        self.order.payment_method = "cod"
        self.order.save(update_fields=["payment_method"])
        self.order.payment_attempts.all().delete()
        self.client.force_authenticate(user=self.customer.user)

        response = self.client.patch(
            reverse("customer-cancel-order", args=[self.order.pk]),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.order.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("8.00"))
        self.assertEqual(self.order.status, "cancelled")
        self.assertEqual(self.item.status, "cancelled")


class OrderCreateIdempotencyTests(TestCase):
    def setUp(self):
        customer_user = User.objects.create_user(
            username="customer",
            password="unused",
        )
        self.customer = UserProfile.objects.create(
            user=customer_user,
            role="customer",
            mobile="1111111111",
        )
        farmer_user = User.objects.create_user(
            username="farmer",
            password="unused",
        )
        farmer = UserProfile.objects.create(
            user=farmer_user,
            role="farmer",
            mobile="2222222222",
        )
        self.product = Product.objects.create(
            seller=farmer,
            name="Ragi",
            category="millets",
            price=Decimal("10.00"),
            quantity=Decimal("200.00"),
            unit="kg",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=customer_user)
        self.payload = {
            "delivery_name": "Test Buyer",
            "delivery_mobile": "1234567890",
            "address_line": "1 Test Street",
            "village": "Test Village",
            "taluk": "Test Taluk",
            "district": "Test District",
            "state": "Karnataka",
            "pincode": "560001",
            "payment_method": "cod",
            "items": [{"product": self.product.pk, "quantity": "20"}],
        }
        self.idempotency_key = str(uuid.uuid4())

    def test_repeated_key_returns_existing_cod_order_without_second_reservation(self):
        first_response = self.client.post(
            reverse("order-create"),
            self.payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )
        second_response = self.client.post(
            reverse("order-create"),
            self.payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 200)
        self.assertEqual(first_response.data["id"], second_response.data["id"])
        self.assertEqual(Order.objects.filter(buyer=self.customer).count(), 1)
        self.assertEqual(OrderItem.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("180.00"))
        self.assertEqual(
            OrderItem.objects.get().quantity_unit,
            "kg",
        )

    def test_upi_order_creation_is_pending_server_priced_and_idempotent(self):
        upi_payload = {**self.payload, "payment_method": "upi"}
        first_response = self.client.post(
            reverse("order-create"),
            upi_payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )
        retry_response = self.client.post(
            reverse("order-create"),
            upi_payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(retry_response.status_code, 200)
        self.assertEqual(first_response.data["id"], retry_response.data["id"])
        self.assertEqual(first_response.data["payment_method"], "upi")
        self.assertEqual(first_response.data["payment_status"], "pending")
        self.assertEqual(first_response.data["total_amount"], "200.00")
        self.assertEqual(
            Order.objects.filter(buyer=self.customer).count(),
            1,
        )
        self.assertEqual(OrderItem.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("180.00"))

    def test_upi_order_validation_rejects_bad_method_and_rolls_back_stock(self):
        invalid_method = self.client.post(
            reverse("order-create"),
            {**self.payload, "payment_method": "card"},
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )
        invalid_quantity = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "payment_method": "upi",
                "items": [{"product": self.product.pk, "quantity": "201"}],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )

        self.assertEqual(invalid_method.status_code, 400)
        self.assertEqual(invalid_quantity.status_code, 400)
        self.assertEqual(Order.objects.filter(buyer=self.customer).count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("200.00"))

    def test_reusing_key_with_different_payload_is_rejected(self):
        first_response = self.client.post(
            reverse("order-create"),
            self.payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )
        changed_payload = {
            **self.payload,
            "items": [{"product": self.product.pk, "quantity": "30"}],
        }
        second_response = self.client.post(
            reverse("order-create"),
            changed_payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=self.idempotency_key,
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 400)
        self.assertEqual(Order.objects.filter(buyer=self.customer).count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("180.00"))

    def test_direct_api_rejects_19kg_and_accepts_20kg_and_99kg(self):
        response = self.client.post(
            reverse("order-create"),
            {**self.payload, "items": [{"product": self.product.pk, "quantity": "19"}]},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("20 kg", str(response.data))
        self.assertEqual(Order.objects.filter(buyer=self.customer).count(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("200.00"))

        for quantity in ("20", "99"):
            with self.subTest(quantity=quantity):
                product = Product.objects.create(
                    seller=self.product.seller,
                    name=f"Ragi {quantity}",
                    category="millets",
                    price="10.00",
                    quantity="200.00",
                    unit="kg",
                )
                response = self.client.post(
                    reverse("order-create"),
                    {
                        **self.payload,
                        "items": [{"product": product.pk, "quantity": quantity}],
                    },
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
                )
                self.assertEqual(response.status_code, 201, response.data)
                self.assertEqual(
                    response.data["items"][0]["quantity_unit"],
                    "kg",
                )
                product.refresh_from_db()
                self.assertEqual(
                    product.quantity,
                    Decimal("200.00") - Decimal(quantity),
                )

    def test_product_units_are_converted_for_minimum_validation_and_stock(self):
        quintal_product = Product.objects.create(
            seller=self.product.seller,
            name="Quintal grain",
            category="cereals",
            price="100.00",
            quantity="1.00",
            unit="quintal",
        )
        below_minimum = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "items": [{"product": quintal_product.pk, "quantity": "0.19"}],
            },
            format="json",
        )
        self.assertEqual(below_minimum.status_code, 400)
        self.assertIn("20 kg", str(below_minimum.data))

        accepted = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "items": [{"product": quintal_product.pk, "quantity": "0.2"}],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        self.assertEqual(accepted.status_code, 201, accepted.data)
        quintal_product.refresh_from_db()
        self.assertEqual(quintal_product.quantity, Decimal("0.80"))
        self.assertEqual(accepted.data["total_amount"], "20.00")
        self.assertEqual(
            accepted.data["items"][0]["quantity_unit"],
            "quintal",
        )

        quintal_product.quantity = Decimal("80.000")
        quintal_product.unit = "kg"
        quintal_product.save(update_fields=["quantity", "unit"])
        cancelled = self.client.patch(
            reverse("customer-cancel-order", args=[accepted.data["id"]]),
            {},
            format="json",
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        quintal_product.refresh_from_db()
        self.assertEqual(quintal_product.quantity, Decimal("100.000"))

        tonne_product = Product.objects.create(
            seller=self.product.seller,
            name="Tonne grain",
            category="cereals",
            price="100.00",
            quantity="0.500",
            unit="ton",
        )
        tonne_order = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "items": [{"product": tonne_product.pk, "quantity": "0.099"}],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        self.assertEqual(tonne_order.status_code, 201, tonne_order.data)
        self.assertEqual(tonne_order.data["total_amount"], "9.90")
        tonne_product.refresh_from_db()
        self.assertEqual(tonne_product.quantity, Decimal("0.401"))

    def test_api_rejects_a_cart_that_has_a_stale_selling_unit(self):
        response = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "items": [
                    {
                        "product": self.product.pk,
                        "quantity": "20",
                        "unit": "quintal",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("selling unit changed", str(response.data))
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("200.000"))

    def test_piece_product_keeps_existing_positive_quantity_rule(self):
        piece_product = Product.objects.create(
            seller=self.product.seller,
            name="Seedling",
            category="millets",
            price="5.00",
            quantity="5.00",
            unit="piece",
        )
        response = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "items": [{"product": piece_product.pk, "quantity": "1"}],
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
        )
        self.assertEqual(response.status_code, 201, response.data)
        piece_product.refresh_from_db()
        self.assertEqual(piece_product.quantity, Decimal("4.00"))

    def test_each_weight_product_enforces_its_own_minimum_atomically(self):
        second_product = Product.objects.create(
            seller=self.product.seller,
            name="Wheat",
            category="cereals",
            price="10.00",
            quantity="100.00",
            unit="kg",
        )
        response = self.client.post(
            reverse("order-create"),
            {
                **self.payload,
                "items": [
                    {"product": self.product.pk, "quantity": "20"},
                    {"product": second_product.pk, "quantity": "19"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.filter(buyer=self.customer).count(), 0)
        self.product.refresh_from_db()
        second_product.refresh_from_db()
        self.assertEqual(self.product.quantity, Decimal("200.00"))
        self.assertEqual(second_product.quantity, Decimal("100.00"))


@override_settings(
    RAZORPAY_ENVIRONMENT="test",
    RAZORPAY_KEY_ID="test-key-id",
    RAZORPAY_KEY_SECRET="test-key-secret",
    RAZORPAY_WEBHOOK_SECRET="test-webhook-secret",
)
class RazorpayPaymentAPITests(TestCase):
    def setUp(self):
        self.customer = self.create_profile(
            "payment-customer",
            "customer",
            "1111111111",
        )
        self.other_customer = self.create_profile(
            "other-payment-customer",
            "customer",
            "2222222222",
        )
        self.farmer = self.create_profile(
            "payment-farmer",
            "farmer",
            "3333333333",
        )
        self.order = Order.objects.create(
            buyer=self.customer,
            payment_method="upi",
            payment_status="pending",
            total_amount=Decimal("125.40"),
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.customer.user)

    def create_profile(self, username, role, mobile):
        user = User.objects.create_user(username=username, password="unused")
        return UserProfile.objects.create(user=user, role=role, mobile=mobile)

    def create_attempt(
        self,
        order=None,
        provider_order_id="order_provider123",
        **overrides,
    ):
        values = {
            "order": order or self.order,
            "provider_order_id": provider_order_id,
            "amount_minor": 12540,
            "currency": "INR",
            "status": PaymentAttempt.Status.PENDING,
            "idempotency_key": uuid.uuid4(),
        }
        values.update(overrides)
        return PaymentAttempt.objects.create(**values)

    def checkout_signature(self, provider_order_id, payment_id):
        return hmac.new(
            b"test-key-secret",
            f"{provider_order_id}|{payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def webhook_request(self, event_type, event_id, entity):
        resource = "refund" if event_type.startswith("refund.") else "payment"
        raw_body = json.dumps(
            {
                "event": event_type,
                "payload": {resource: {"entity": entity}},
            },
            separators=(",", ":"),
        ).encode("utf-8")
        signature = hmac.new(
            b"test-webhook-secret",
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        response = self.client.post(
            reverse("razorpay-payment-webhook"),
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature,
            HTTP_X_RAZORPAY_EVENT_ID=event_id,
        )
        return response, raw_body, signature

    def refund_entity(
        self,
        refund_id="rfnd_provider123",
        amount=5000,
        status="processed",
        payment_id="pay_provider123",
    ):
        return {
            "id": refund_id,
            "payment_id": payment_id,
            "amount": amount,
            "currency": "INR",
            "status": status,
        }

    def captured_payment(self, **overrides):
        payment = {
            "id": "pay_provider123",
            "order_id": "order_provider123",
            "amount": 12540,
            "currency": "INR",
            "status": "captured",
            "captured": True,
        }
        payment.update(overrides)
        return payment

    def test_initiation_uses_server_amount_and_reuses_provider_order(self):
        key = str(uuid.uuid4())
        provider_order = {
            "id": "order_provider123",
            "amount": 12540,
            "currency": "INR",
            "status": "created",
        }
        with patch(
            "orders.payment_services._razorpay_request",
            return_value=provider_order,
        ) as provider_request:
            first = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )
            second = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["key_id"], "test-key-id")
        self.assertEqual(first.data["amount"], 12540)
        self.assertEqual(first.data["currency"], "INR")
        self.assertEqual(first.data["razorpay_order_id"], "order_provider123")
        self.assertNotIn("key_secret", first.data)
        self.assertEqual(provider_request.call_count, 1)
        self.assertEqual(provider_request.call_args.args[2]["amount"], 12540)

    def test_initiation_blocks_a_second_key_while_attempt_is_active(self):
        provider_order = {
            "id": "order_provider123",
            "amount": 12540,
            "currency": "INR",
            "status": "created",
        }
        with patch(
            "orders.payment_services._razorpay_request",
            return_value=provider_order,
        ) as provider_request:
            first = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
            )
            second = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(PaymentAttempt.objects.filter(order=self.order).count(), 1)
        self.assertEqual(provider_request.call_count, 1)

    def test_initiation_requires_order_owner_and_upi_order(self):
        key = str(uuid.uuid4())
        self.client.force_authenticate(user=self.other_customer.user)
        unauthorized = self.client.post(
            reverse("razorpay-payment-initiate", args=[self.order.pk]),
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )
        missing = self.client.post(
            reverse("razorpay-payment-initiate", args=[self.order.pk + 1000]),
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )
        self.client.force_authenticate(user=self.customer.user)
        cod_order = Order.objects.create(
            buyer=self.customer,
            payment_method="cod",
            total_amount=Decimal("125.40"),
        )
        non_upi = self.client.post(
            reverse("razorpay-payment-initiate", args=[cod_order.pk]),
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

        self.assertEqual(unauthorized.status_code, 404)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(non_upi.status_code, 400)
        self.assertEqual(PaymentAttempt.objects.count(), 0)

    def test_initiation_rejects_missing_or_invalid_idempotency_key(self):
        missing = self.client.post(
            reverse("razorpay-payment-initiate", args=[self.order.pk]),
            {},
            format="json",
        )
        invalid = self.client.post(
            reverse("razorpay-payment-initiate", args=[self.order.pk]),
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY="not-a-uuid",
        )

        self.assertEqual(missing.status_code, 400)
        self.assertEqual(invalid.status_code, 400)

    def test_provider_failure_is_reported_and_ambiguous_retry_is_not_recreated(self):
        with patch(
            "orders.payment_services._razorpay_request",
            side_effect=RazorpayProviderError("Provider rejected request."),
        ) as provider_request:
            failed = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
            )

        self.assertEqual(failed.status_code, 502)
        attempt = PaymentAttempt.objects.get(order=self.order)
        self.assertEqual(attempt.status, PaymentAttempt.Status.FAILED)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "failed")
        self.assertEqual(provider_request.call_count, 1)

        retry_key = str(uuid.uuid4())
        with patch(
            "orders.payment_services._razorpay_request",
            side_effect=RazorpayProviderError(
                "Provider outcome may be unknown.",
                retryable=True,
            ),
        ) as ambiguous_request:
            ambiguous = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=retry_key,
            )
            blocked_retry = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
            )

        self.assertEqual(ambiguous.status_code, 503)
        self.assertEqual(blocked_retry.status_code, 409)
        self.assertEqual(ambiguous_request.call_count, 1)
        self.assertEqual(
            PaymentAttempt.objects.filter(order=self.order).count(),
            2,
        )

    def test_invalid_signature_and_mismatched_provider_order_are_rejected(self):
        attempt = self.create_attempt()
        invalid_signature = self.client.post(
            reverse("razorpay-payment-verify", args=[self.order.pk]),
            {
                "razorpay_order_id": attempt.provider_order_id,
                "razorpay_payment_id": "pay_provider123",
                "razorpay_signature": "0" * 64,
            },
            format="json",
        )
        mismatched_order = self.client.post(
            reverse("razorpay-payment-verify", args=[self.order.pk]),
            {
                "razorpay_order_id": "order_someone_else",
                "razorpay_payment_id": "pay_provider123",
                "razorpay_signature": self.checkout_signature(
                    "order_someone_else",
                    "pay_provider123",
                ),
            },
            format="json",
        )

        self.assertEqual(invalid_signature.status_code, 400)
        self.assertEqual(mismatched_order.status_code, 400)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, "pending")

    def test_verification_requires_owner_and_provider_amount_and_currency(self):
        attempt = self.create_attempt()
        payment = self.captured_payment(amount=12541)
        self.client.force_authenticate(user=self.other_customer.user)
        unauthorized = self.client.post(
            reverse("razorpay-payment-verify", args=[self.order.pk]),
            {
                "razorpay_order_id": attempt.provider_order_id,
                "razorpay_payment_id": payment["id"],
                "razorpay_signature": self.checkout_signature(
                    attempt.provider_order_id,
                    payment["id"],
                ),
            },
            format="json",
        )
        self.client.force_authenticate(user=self.customer.user)

        self.assertEqual(unauthorized.status_code, 404)
        for mismatch in (
            {"amount": 12541},
            {"currency": "USD"},
        ):
            payment = self.captured_payment(**mismatch)
            with patch(
                "orders.payment_services._razorpay_request",
                return_value=payment,
            ):
                mismatch_response = self.client.post(
                    reverse("razorpay-payment-verify", args=[self.order.pk]),
                    {
                        "razorpay_order_id": attempt.provider_order_id,
                        "razorpay_payment_id": payment["id"],
                        "razorpay_signature": self.checkout_signature(
                            attempt.provider_order_id,
                            payment["id"],
                        ),
                        "amount": 1,
                        "status": "captured",
                    },
                    format="json",
                )
            self.assertEqual(mismatch_response.status_code, 400)

        self.order.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(self.order.payment_status, "pending")
        self.assertNotEqual(attempt.status, PaymentAttempt.Status.CAPTURED)

    def test_captured_payment_is_confirmed_and_duplicate_verification_is_idempotent(self):
        attempt = self.create_attempt()
        payment = self.captured_payment()
        body = {
            "razorpay_order_id": attempt.provider_order_id,
            "razorpay_payment_id": payment["id"],
            "razorpay_signature": self.checkout_signature(
                attempt.provider_order_id,
                payment["id"],
            ),
        }

        with patch(
            "orders.payment_services._razorpay_request",
            return_value=payment,
        ) as provider_request:
            first = self.client.post(
                reverse("razorpay-payment-verify", args=[self.order.pk]),
                body,
                format="json",
            )
            second = self.client.post(
                reverse("razorpay-payment-verify", args=[self.order.pk]),
                body,
                format="json",
            )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["payment_status"], "paid")
        self.assertEqual(provider_request.call_count, 1)
        self.order.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(attempt.status, PaymentAttempt.Status.CAPTURED)
        self.assertEqual(attempt.provider_payment_id, payment["id"])

    def test_non_captured_payment_never_marks_order_paid(self):
        attempt = self.create_attempt()
        payment = self.captured_payment(status="authorized", captured=False)
        with patch(
            "orders.payment_services._razorpay_request",
            return_value=payment,
        ):
            response = self.client.post(
                reverse("razorpay-payment-verify", args=[self.order.pk]),
                {
                    "razorpay_order_id": attempt.provider_order_id,
                    "razorpay_payment_id": payment["id"],
                    "razorpay_signature": self.checkout_signature(
                        attempt.provider_order_id,
                        payment["id"],
                    ),
                },
                format="json",
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["payment_status"], "pending")
        self.order.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(self.order.payment_status, "pending")
        self.assertEqual(attempt.status, PaymentAttempt.Status.AUTHORIZED)

    def test_payment_status_is_owner_only_and_hides_idempotency_key(self):
        attempt = self.create_attempt()
        self.client.force_authenticate(user=self.other_customer.user)
        unauthorized = self.client.get(
            reverse("order-payment-status", args=[self.order.pk])
        )
        self.client.force_authenticate(user=self.customer.user)
        allowed = self.client.get(
            reverse("order-payment-status", args=[self.order.pk])
        )

        self.assertEqual(unauthorized.status_code, 404)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.data["attempts"][0]["id"], attempt.pk)
        self.assertNotIn("idempotency_key", allowed.data["attempts"][0])

    def test_webhook_signature_is_validated_against_raw_body(self):
        raw_body = b'{"event":"payment.captured","payload":{}}'
        invalid = self.client.post(
            reverse("razorpay-payment-webhook"),
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE="0" * 64,
            HTTP_X_RAZORPAY_EVENT_ID="event-invalid",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(PaymentWebhookEvent.objects.count(), 0)

        signature_for_other_body = hmac.new(
            b"test-webhook-secret",
            b'{"event": "payment.captured","payload":{}}',
            hashlib.sha256,
        ).hexdigest()
        raw_body_response = self.client.post(
            reverse("razorpay-payment-webhook"),
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature_for_other_body,
            HTTP_X_RAZORPAY_EVENT_ID="event-raw-body",
        )
        self.assertEqual(raw_body_response.status_code, 400)
        self.assertEqual(PaymentWebhookEvent.objects.count(), 0)

    def test_webhook_capture_is_idempotent_and_records_event_without_payload(self):
        attempt = self.create_attempt()
        payment = self.captured_payment()
        first, raw_body, signature = self.webhook_request(
            "payment.captured",
            "event-capture-1",
            payment,
        )
        duplicate = self.client.post(
            reverse("razorpay-payment-webhook"),
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature,
            HTTP_X_RAZORPAY_EVENT_ID="event-capture-1",
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["status"], "processed")
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.data["status"], "duplicate")
        self.assertEqual(PaymentWebhookEvent.objects.count(), 1)
        event = PaymentWebhookEvent.objects.get()
        self.assertEqual(event.processing_status, "processed")
        self.assertFalse(hasattr(event, "payload"))
        self.order.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(attempt.status, PaymentAttempt.Status.CAPTURED)

    def test_late_failure_webhook_does_not_downgrade_captured_payment(self):
        attempt = self.create_attempt(
            status=PaymentAttempt.Status.CAPTURED,
            provider_payment_id="pay_provider123",
        )
        self.order.payment_status = "paid"
        self.order.save(update_fields=["payment_status"])
        failure = self.captured_payment(
            status="failed",
            captured=False,
        )
        failure_response, _, _ = self.webhook_request(
            "payment.failed",
            "event-late-failure",
            failure,
        )

        self.assertEqual(failure_response.status_code, 200)
        self.order.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(attempt.status, PaymentAttempt.Status.CAPTURED)

    def test_unknown_order_creation_outcome_recovers_by_receipt_lookup(self):
        idempotency_key = str(uuid.uuid4())
        provider_order = {
            "id": "order_recovered123",
            "amount": 12540,
            "currency": "INR",
            "receipt": "",
            "status": "created",
            "notes": {},
        }

        def provider_request(method, path, payload=None):
            if method == "POST":
                raise RazorpayProviderError(
                    "Provider outcome may be unknown.",
                    retryable=True,
                )
            attempt = PaymentAttempt.objects.get(order=self.order)
            provider_order["receipt"] = (
                f"fog-{attempt.idempotency_key.hex}"
            )
            provider_order["notes"] = {
                "internal_order_id": str(self.order.pk),
                "payment_attempt_id": str(attempt.pk),
            }
            return {"entity": "collection", "count": 1, "items": [provider_order]}

        with patch(
            "orders.payment_services._razorpay_request",
            side_effect=provider_request,
        ) as provider_api:
            timed_out = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=idempotency_key,
            )
            attempt = PaymentAttempt.objects.get(order=self.order)
            self.assertEqual(
                attempt.status,
                PaymentAttempt.Status.RECONCILIATION_REQUIRED,
            )
            recovered = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=idempotency_key,
            )

        self.assertEqual(timed_out.status_code, 503)
        self.assertEqual(recovered.status_code, 200)
        self.assertEqual(
            recovered.data["razorpay_order_id"],
            "order_recovered123",
        )
        self.assertEqual(provider_api.call_count, 2)
        self.assertEqual(provider_api.call_args_list[0].args[0], "POST")
        self.assertEqual(provider_api.call_args_list[1].args[0], "GET")
        self.assertIn("receipt=", provider_api.call_args_list[1].args[1])
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(
            attempt.reconciliation_state,
            PaymentAttempt.ReconciliationState.MATCHED,
        )

    def test_no_match_requires_manual_confirmation_before_new_attempt(self):
        key = str(uuid.uuid4())
        provider_order = {
            "id": "order_after_reconciliation",
            "amount": 12540,
            "currency": "INR",
            "status": "created",
        }
        with patch(
            "orders.payment_services._razorpay_request",
            side_effect=[
                RazorpayProviderError(
                    "Provider outcome may be unknown.",
                    retryable=True,
                ),
                {"entity": "collection", "count": 0, "items": []},
                provider_order,
            ],
        ) as provider_api:
            initial = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )
            unresolved = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )

            attempt = PaymentAttempt.objects.get(order=self.order)
            self.assertEqual(
                attempt.reconciliation_state,
                PaymentAttempt.ReconciliationState.NO_MATCH,
            )
            call_command(
                "reconcile_payment_attempt",
                str(attempt.pk),
                "--confirm-provider-order-absent",
                "--reason",
                "Checked provider dashboard; no matching order exists.",
            )
            retried = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid.uuid4()),
            )

        self.assertEqual(initial.status_code, 503)
        self.assertEqual(unresolved.status_code, 409)
        self.assertEqual(retried.status_code, 200)
        self.assertEqual(provider_api.call_count, 3)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.FAILED)
        self.assertEqual(
            attempt.reconciliation_state,
            PaymentAttempt.ReconciliationState.CONFIRMED_ABSENT,
        )
        self.assertTrue(attempt.reconciliation_note)

    def test_ambiguous_multiple_receipt_matches_are_not_attached(self):
        key = str(uuid.uuid4())
        with patch(
            "orders.payment_services._razorpay_request",
            side_effect=[
                RazorpayProviderError(
                    "Provider outcome may be unknown.",
                    retryable=True,
                ),
                {
                    "entity": "collection",
                    "count": 2,
                    "items": [
                        {
                            "id": "order_ambiguous1",
                            "receipt": "placeholder",
                            "amount": 12540,
                            "currency": "INR",
                            "status": "created",
                        },
                        {
                            "id": "order_ambiguous2",
                            "receipt": "placeholder",
                            "amount": 12540,
                            "currency": "INR",
                            "status": "created",
                        },
                    ],
                },
            ],
        ):
            initial = self.client.post(
                reverse("razorpay-payment-initiate", args=[self.order.pk]),
                {},
                format="json",
                HTTP_IDEMPOTENCY_KEY=key,
            )
            attempt = PaymentAttempt.objects.get(order=self.order)
            items = [
                {
                    **item,
                    "receipt": f"fog-{attempt.idempotency_key.hex}",
                }
                for item in [
                    {
                        "id": "order_ambiguous1",
                        "amount": 12540,
                        "currency": "INR",
                        "status": "created",
                    },
                    {
                        "id": "order_ambiguous2",
                        "amount": 12540,
                        "currency": "INR",
                        "status": "created",
                    },
                ]
            ]
            with patch(
                "orders.payment_services._razorpay_request",
                return_value={
                    "entity": "collection",
                    "count": 2,
                    "items": items,
                },
            ):
                unresolved = self.client.post(
                    reverse(
                        "razorpay-payment-initiate",
                        args=[self.order.pk],
                    ),
                    {},
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=key,
                )

        self.assertEqual(initial.status_code, 503)
        self.assertEqual(unresolved.status_code, 409)
        attempt.refresh_from_db()
        self.assertEqual(attempt.provider_order_id, None)
        self.assertEqual(
            attempt.reconciliation_state,
            PaymentAttempt.ReconciliationState.AMBIGUOUS,
        )

    def test_operator_can_safely_match_a_dashboard_verified_order(self):
        attempt = self.create_attempt(
            provider_order_id=None,
            status=PaymentAttempt.Status.RECONCILIATION_REQUIRED,
        )
        attempt.reconciliation_state = (
            PaymentAttempt.ReconciliationState.AMBIGUOUS
        )
        attempt.save(update_fields=["reconciliation_state"])
        provider_order = {
            "id": "order_manually_selected123",
            "amount": attempt.amount_minor,
            "currency": attempt.currency,
            "receipt": f"fog-{attempt.idempotency_key.hex}",
            "status": "created",
            "amount_paid": 0,
            "notes": {
                "internal_order_id": str(self.order.pk),
                "payment_attempt_id": str(attempt.pk),
            },
        }

        with patch(
            "orders.payment_services._razorpay_request",
            return_value=provider_order,
        ) as provider_api:
            call_command(
                "reconcile_payment_attempt",
                str(attempt.pk),
                "--provider-order-id",
                provider_order["id"],
                "--reason",
                "Matched receipt and amount in Razorpay Dashboard.",
            )

        attempt.refresh_from_db()
        self.assertEqual(provider_api.call_count, 1)
        self.assertEqual(
            provider_api.call_args.args,
            ("GET", "orders/order_manually_selected123"),
        )
        self.assertEqual(
            attempt.provider_order_id,
            "order_manually_selected123",
        )
        self.assertEqual(attempt.status, PaymentAttempt.Status.PENDING)
        self.assertEqual(
            attempt.reconciliation_state,
            PaymentAttempt.ReconciliationState.MATCHED,
        )
        self.assertIn("Matched receipt and amount", attempt.reconciliation_note)

    def test_partial_and_full_refunds_are_idempotent_and_monotonic(self):
        attempt = self.create_attempt(
            status=PaymentAttempt.Status.CAPTURED,
            provider_payment_id="pay_provider123",
        )
        self.order.payment_status = "paid"
        self.order.save(update_fields=["payment_status"])

        first, raw_body, signature = self.webhook_request(
            "refund.processed",
            "event-refund-1",
            self.refund_entity(amount=4000),
        )
        duplicate_event = self.client.post(
            reverse("razorpay-payment-webhook"),
            data=raw_body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=signature,
            HTTP_X_RAZORPAY_EVENT_ID="event-refund-1",
        )
        duplicate_refund = self.webhook_request(
            "refund.processed",
            "event-refund-1b",
            self.refund_entity(amount=4000),
        )[0]

        self.assertEqual(first.status_code, 200)
        self.assertEqual(duplicate_event.data["status"], "duplicate")
        self.assertEqual(duplicate_refund.status_code, 200)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(attempt.amount_refunded_minor, 4000)
        self.assertEqual(attempt.status, PaymentAttempt.Status.PARTIALLY_REFUNDED)
        self.assertEqual(self.order.payment_status, "partially_refunded")
        self.assertEqual(PaymentRefund.objects.count(), 1)

        full_refund, _, _ = self.webhook_request(
            "refund.processed",
            "event-refund-2",
            self.refund_entity(
                refund_id="rfnd_provider456",
                amount=8540,
            ),
        )
        self.assertEqual(full_refund.status_code, 200)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(attempt.amount_refunded_minor, 12540)
        self.assertEqual(attempt.status, PaymentAttempt.Status.REFUNDED)
        self.assertEqual(self.order.payment_status, "refunded")
        self.assertEqual(PaymentRefund.objects.count(), 2)

        late_failure, _, _ = self.webhook_request(
            "refund.failed",
            "event-refund-late-failure",
            self.refund_entity(
                refund_id="rfnd_provider456",
                amount=8540,
                status="failed",
            ),
        )
        self.assertEqual(late_failure.status_code, 200)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(attempt.status, PaymentAttempt.Status.REFUNDED)
        self.assertEqual(self.order.payment_status, "refunded")

    def test_refund_created_and_failed_events_do_not_mark_payment_refunded(self):
        attempt = self.create_attempt(
            status=PaymentAttempt.Status.CAPTURED,
            provider_payment_id="pay_provider123",
        )
        self.order.payment_status = "paid"
        self.order.save(update_fields=["payment_status"])

        pending, _, _ = self.webhook_request(
            "refund.created",
            "event-refund-pending",
            self.refund_entity(status="pending"),
        )
        failed, _, _ = self.webhook_request(
            "refund.failed",
            "event-refund-failed",
            self.refund_entity(
                refund_id="rfnd_failed123",
                status="failed",
            ),
        )

        self.assertEqual(pending.status_code, 200)
        self.assertEqual(failed.status_code, 200)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(attempt.amount_refunded_minor, 0)
        self.assertEqual(attempt.status, PaymentAttempt.Status.CAPTURED)
        self.assertEqual(self.order.payment_status, "paid")

    def test_late_payment_failure_does_not_downgrade_partial_refund(self):
        attempt = self.create_attempt(
            status=PaymentAttempt.Status.CAPTURED,
            provider_payment_id="pay_provider123",
        )
        self.order.payment_status = "paid"
        self.order.save(update_fields=["payment_status"])
        refund, _, _ = self.webhook_request(
            "refund.processed",
            "event-refund-before-late-payment-failure",
            self.refund_entity(amount=4000),
        )
        failed_payment = self.captured_payment(
            status="failed",
            captured=False,
        )
        failure, _, _ = self.webhook_request(
            "payment.failed",
            "event-payment-failure-after-partial-refund",
            failed_payment,
        )

        self.assertEqual(refund.status_code, 200)
        self.assertEqual(failure.status_code, 200)
        attempt.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(
            attempt.status,
            PaymentAttempt.Status.PARTIALLY_REFUNDED,
        )
        self.assertEqual(attempt.amount_refunded_minor, 4000)
        self.assertEqual(self.order.payment_status, "partially_refunded")

    def test_refund_overpayment_is_rejected_without_state_change(self):
        attempt = self.create_attempt(
            status=PaymentAttempt.Status.CAPTURED,
            provider_payment_id="pay_provider123",
        )
        response, _, _ = self.webhook_request(
            "refund.processed",
            "event-refund-too-large",
            self.refund_entity(amount=12541),
        )

        self.assertEqual(response.status_code, 400)
        attempt.refresh_from_db()
        self.assertEqual(attempt.amount_refunded_minor, 0)
        self.assertEqual(attempt.status, PaymentAttempt.Status.CAPTURED)
        self.assertEqual(PaymentRefund.objects.count(), 0)

    def test_provider_payment_snapshot_recognizes_partial_refund(self):
        attempt = self.create_attempt()
        payment = self.captured_payment(
            amount_refunded=3000,
            refund_status="partial",
        )
        with patch(
            "orders.payment_services._razorpay_request",
            return_value=payment,
        ):
            response = self.client.post(
                reverse("razorpay-payment-verify", args=[self.order.pk]),
                {
                    "razorpay_order_id": attempt.provider_order_id,
                    "razorpay_payment_id": payment["id"],
                    "razorpay_signature": self.checkout_signature(
                        attempt.provider_order_id,
                        payment["id"],
                    ),
                },
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        attempt.refresh_from_db()
        self.assertEqual(attempt.amount_refunded_minor, 3000)
        self.assertEqual(
            attempt.status,
            PaymentAttempt.Status.PARTIALLY_REFUNDED,
        )
        self.assertEqual(self.order.payment_status, "partially_refunded")


@override_settings(
    RAZORPAY_ENVIRONMENT="test",
    RAZORPAY_KEY_ID="test-key-id",
    RAZORPAY_KEY_SECRET="test-key-secret",
    RAZORPAY_WEBHOOK_SECRET="test-webhook-secret",
)
class ConcurrentPaymentWebhookTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.customer = self.create_profile(
            "concurrent-customer",
            "customer",
            "1111111111",
        )
        self.farmer = self.create_profile(
            "concurrent-farmer",
            "farmer",
            "2222222222",
        )
        self.product = Product.objects.create(
            seller=self.farmer,
            name="Ragi",
            category="millets",
            price=Decimal("10.00"),
            quantity=Decimal("6.00"),
            unit="kg",
        )
        self.order = Order.objects.create(
            buyer=self.customer,
            payment_method="upi",
            payment_status="pending",
            total_amount=Decimal("20.00"),
        )
        self.item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            seller=self.farmer,
            quantity=Decimal("2.00"),
            unit_price=Decimal("10.00"),
        )
        self.attempt = PaymentAttempt.objects.create(
            order=self.order,
            provider_order_id="order_concurrent123",
            amount_minor=2000,
            status=PaymentAttempt.Status.PENDING,
            idempotency_key=uuid.uuid4(),
        )

    def create_profile(self, username, role, mobile):
        user = User.objects.create_user(username=username, password="unused")
        return UserProfile.objects.create(user=user, role=role, mobile=mobile)

    def signed_capture(self, event_id):
        raw_body = json.dumps(
            {
                "event": "payment.captured",
                "payload": {
                    "payment": {
                        "entity": {
                            "id": "pay_concurrent123",
                            "order_id": "order_concurrent123",
                            "amount": 2000,
                            "currency": "INR",
                            "status": "captured",
                            "captured": True,
                        }
                    }
                },
            },
            separators=(",", ":"),
        ).encode("utf-8")
        signature = hmac.new(
            b"test-webhook-secret",
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return raw_body, signature, event_id

    def run_concurrently(self, callbacks):
        barrier = threading.Barrier(len(callbacks))
        results = [None] * len(callbacks)
        errors = []

        def worker(index, callback):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                results[index] = callback()
            except BaseException as exc:
                errors.append(exc)
            finally:
                close_old_connections()

        threads = [
            threading.Thread(target=worker, args=(index, callback))
            for index, callback in enumerate(callbacks)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])
        return results

    def dispatch_webhook(self, webhook):
        raw_body, signature, event_id = webhook
        return process_razorpay_webhook(raw_body, signature, event_id)

    def test_concurrent_duplicate_webhooks_are_processed_once(self):
        webhook = self.signed_capture("event-concurrent-capture")
        results = self.run_concurrently(
            [
                lambda: self.dispatch_webhook(webhook),
                lambda: self.dispatch_webhook(webhook),
            ]
        )

        self.assertCountEqual(results, ["processed", "duplicate"])
        self.assertEqual(PaymentWebhookEvent.objects.count(), 1)
        self.order.refresh_from_db()
        self.attempt.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(self.attempt.status, PaymentAttempt.Status.CAPTURED)

    def test_payment_capture_racing_customer_cancellation_preserves_stock(self):
        webhook = self.signed_capture("event-capture-vs-cancel")

        def cancel_order():
            client = APIClient()
            client.force_authenticate(user=self.customer.user)
            response = client.patch(
                reverse("customer-cancel-order", args=[self.order.pk]),
                {},
                format="json",
            )
            return response.status_code

        results = self.run_concurrently(
            [
                lambda: self.dispatch_webhook(webhook),
                cancel_order,
            ]
        )

        self.assertIn("processed", results)
        self.assertIn(400, results)
        self.order.refresh_from_db()
        self.attempt.refresh_from_db()
        self.item.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(self.order.status, "pending")
        self.assertEqual(self.attempt.status, PaymentAttempt.Status.CAPTURED)
        self.assertEqual(self.item.status, "pending")
        self.assertEqual(self.product.quantity, Decimal("6.00"))

    def test_payment_capture_racing_farmer_rejection_preserves_stock(self):
        webhook = self.signed_capture("event-capture-vs-reject")

        def reject_item():
            client = APIClient()
            client.force_authenticate(user=self.farmer.user)
            response = client.patch(
                reverse("farmer-order-status", args=[self.item.pk]),
                {"status": "rejected"},
                format="json",
            )
            return response.status_code

        results = self.run_concurrently(
            [
                lambda: self.dispatch_webhook(webhook),
                reject_item,
            ]
        )

        self.assertIn("processed", results)
        self.assertIn(400, results)
        self.order.refresh_from_db()
        self.attempt.refresh_from_db()
        self.item.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.order.payment_status, "paid")
        self.assertEqual(self.attempt.status, PaymentAttempt.Status.CAPTURED)
        self.assertEqual(self.item.status, "pending")
        self.assertEqual(self.product.quantity, Decimal("6.00"))
