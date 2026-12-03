import base64
import hashlib
import hmac
import http.client
import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import (
    Order,
    PaymentAttempt,
    PaymentRefund,
    PaymentWebhookEvent,
)


RAZORPAY_API_HOST = "api.razorpay.com"
ACTIVE_ATTEMPT_STATUSES = [
    PaymentAttempt.Status.CREATED,
    PaymentAttempt.Status.PENDING,
    PaymentAttempt.Status.AUTHORIZED,
    PaymentAttempt.Status.RECONCILIATION_REQUIRED,
]
CAPTURED_ATTEMPT_STATUSES = [
    PaymentAttempt.Status.CAPTURED,
    PaymentAttempt.Status.PARTIALLY_REFUNDED,
    PaymentAttempt.Status.REFUNDED,
]


@dataclass(frozen=True)
class RazorpayConfiguration:
    key_id: str = field(repr=False)
    key_secret: str = field(repr=False)


class PaymentFlowError(Exception):
    pass


class PaymentInitiationInProgress(PaymentFlowError):
    pass


class PaymentReconciliationRequired(PaymentFlowError):
    pass


class PaymentNotEligible(PaymentFlowError):
    pass


class PaymentVerificationError(PaymentFlowError):
    pass


class WebhookProcessingError(PaymentFlowError):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.status_code = status_code


class RazorpayProviderError(Exception):
    def __init__(self, message, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def _ensure_test_environment():
    if settings.RAZORPAY_ENVIRONMENT != "test":
        raise ImproperlyConfigured(
            "Only Razorpay test-mode configuration is enabled."
        )


def get_razorpay_configuration():
    _ensure_test_environment()

    configuration = RazorpayConfiguration(
        key_id=settings.RAZORPAY_KEY_ID,
        key_secret=settings.RAZORPAY_KEY_SECRET,
    )

    if not configuration.key_id or not configuration.key_secret:
        raise ImproperlyConfigured(
            "Razorpay test API credentials must be provided through environment variables."
        )

    return configuration


def get_razorpay_webhook_secret():
    _ensure_test_environment()
    secret = settings.RAZORPAY_WEBHOOK_SECRET

    if not secret:
        raise ImproperlyConfigured(
            "The Razorpay webhook secret must be provided through an environment variable."
        )

    return secret


def amount_to_minor_units(amount, currency="INR"):
    if currency != "INR":
        raise ValueError("Only INR amounts are supported.")

    try:
        value = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Amount must be a valid decimal number.") from exc

    if not value.is_finite() or value <= 0:
        raise ValueError("Amount must be greater than zero.")

    if value != value.quantize(Decimal("0.01")):
        raise ValueError("INR amounts must have no more than two decimal places.")

    return int(value * 100)


def order_has_confirmed_payment(order):
    return order.payment_status in [
        "paid",
        "partially_refunded",
        "refunded",
    ] or order.payment_attempts.filter(
        status__in=CAPTURED_ATTEMPT_STATUSES
    ).exists()


def order_has_payment_in_progress(order):
    return order.payment_attempts.filter(
        status__in=ACTIVE_ATTEMPT_STATUSES
    ).exists()


def verify_checkout_signature(provider_order_id, payment_id, signature):
    configuration = get_razorpay_configuration()
    message = f"{provider_order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(
        configuration.key_secret.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(raw_body, signature):
    secret = get_razorpay_webhook_secret()
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def _razorpay_request(method, path, payload=None):
    configuration = get_razorpay_configuration()
    token = base64.b64encode(
        f"{configuration.key_id}:{configuration.key_secret}".encode("utf-8")
    ).decode("ascii")
    body = (
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if payload is not None
        else None
    )
    headers = {
        "Authorization": f"Basic {token}",
        "Accept": "application/json",
    }

    if body is not None:
        headers["Content-Type"] = "application/json"

    connection = http.client.HTTPSConnection(RAZORPAY_API_HOST, timeout=10)

    try:
        connection.request(method, f"/v1/{path.lstrip('/')}", body, headers)
        response = connection.getresponse()
        raw_response = response.read()
        status_code = response.status
    except (http.client.HTTPException, OSError, TimeoutError) as exc:
        raise RazorpayProviderError(
            "The payment provider request failed; its outcome may be unknown.",
            retryable=True,
        ) from exc
    finally:
        connection.close()

    if status_code < 200 or status_code >= 300:
        raise RazorpayProviderError(
            "The payment provider rejected or could not complete the request.",
            retryable=status_code == 429 or status_code >= 500,
        )

    try:
        result = json.loads(raw_response.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise RazorpayProviderError(
            "The payment provider returned an invalid response.",
            retryable=True,
        ) from exc

    if not isinstance(result, dict):
        raise RazorpayProviderError(
            "The payment provider returned an invalid response.",
            retryable=True,
        )

    return result


def create_razorpay_order(attempt):
    return _razorpay_request(
        "POST",
        "orders",
        {
            "amount": attempt.amount_minor,
            "currency": attempt.currency,
            "receipt": provider_order_receipt(attempt),
            "notes": {
                "internal_order_id": str(attempt.order_id),
                "payment_attempt_id": str(attempt.pk),
            },
        },
    )


def fetch_razorpay_payment(payment_id):
    return _razorpay_request(
        "GET",
        f"payments/{quote(payment_id, safe='')}",
    )


def fetch_razorpay_orders_by_receipt(receipt):
    query = urlencode({"receipt": receipt, "count": 100})
    return _razorpay_request("GET", f"orders?{query}")


def fetch_razorpay_order(provider_order_id):
    return _razorpay_request(
        "GET",
        f"orders/{quote(provider_order_id, safe='')}",
    )


def fetch_razorpay_order_payments(provider_order_id):
    return _razorpay_request(
        "GET",
        f"orders/{quote(provider_order_id, safe='')}/payments",
    )


def provider_order_receipt(attempt):
    return f"fog-{attempt.idempotency_key.hex}"


def _attempt_checkout_data(attempt):
    return {
        "razorpay_order_id": attempt.provider_order_id,
        "amount": attempt.amount_minor,
        "currency": attempt.currency,
        "order_id": attempt.order_id,
        "payment_attempt_id": attempt.pk,
    }


def _set_order_payment_status(order):
    captured_attempts = list(
        order.payment_attempts.filter(
            status__in=CAPTURED_ATTEMPT_STATUSES
        ).values_list("amount_minor", "amount_refunded_minor")
    )
    if captured_attempts:
        captured_total = sum(amount for amount, _ in captured_attempts)
        refunded_total = sum(refunded for _, refunded in captured_attempts)
        if refunded_total >= captured_total:
            next_status = "refunded"
        elif refunded_total:
            next_status = "partially_refunded"
        else:
            next_status = "paid"
    elif order.payment_status in {"paid", "partially_refunded", "refunded"}:
        next_status = order.payment_status
    elif order.payment_attempts.filter(status__in=ACTIVE_ATTEMPT_STATUSES).exists():
        next_status = "pending"
    elif order.payment_attempts.exists():
        next_status = "failed"
    else:
        next_status = "pending"

    if order.payment_status != next_status:
        order.payment_status = next_status
        order.save(update_fields=["payment_status"])


def _mark_attempt_failed(attempt_id):
    with transaction.atomic():
        attempt_ref = PaymentAttempt.objects.filter(pk=attempt_id).values(
            "order_id"
        ).first()
        if not attempt_ref:
            return

        order = Order.objects.select_for_update().get(pk=attempt_ref["order_id"])
        attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)

        if attempt.status not in CAPTURED_ATTEMPT_STATUSES:
            attempt.status = PaymentAttempt.Status.FAILED
            attempt.save(update_fields=["status", "updated_at"])
            _set_order_payment_status(order)


def _record_reconciliation_state(attempt_id, state, note=""):
    with transaction.atomic():
        attempt_ref = PaymentAttempt.objects.filter(pk=attempt_id).values(
            "order_id"
        ).first()
        if not attempt_ref:
            return

        order = Order.objects.select_for_update().get(pk=attempt_ref["order_id"])
        attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
        if attempt.provider_order_id:
            return

        attempt.status = PaymentAttempt.Status.RECONCILIATION_REQUIRED
        attempt.reconciliation_state = state
        attempt.reconciliation_checked_at = timezone.now()
        attempt.reconciliation_note = note[:255]
        attempt.save(
            update_fields=[
                "status",
                "reconciliation_state",
                "reconciliation_checked_at",
                "reconciliation_note",
                "updated_at",
            ]
        )
        _set_order_payment_status(order)


def _reconciled_order_matches(attempt, provider_order):
    if not isinstance(provider_order, dict):
        return False
    if provider_order.get("receipt") != provider_order_receipt(attempt):
        return False
    if provider_order.get("amount") != attempt.amount_minor:
        return False
    if provider_order.get("currency") != attempt.currency:
        return False
    notes = provider_order.get("notes")
    if isinstance(notes, dict):
        if notes.get("payment_attempt_id") not in (None, str(attempt.pk)):
            return False
        if notes.get("internal_order_id") not in (None, str(attempt.order_id)):
            return False
    return (
        isinstance(provider_order.get("id"), str)
        and bool(provider_order["id"])
        and len(provider_order["id"]) <= 100
    )


def _save_reconciled_order(
    attempt_id,
    provider_order,
    payment=None,
    reconciliation_note="",
):
    with transaction.atomic():
        attempt_ref = PaymentAttempt.objects.filter(pk=attempt_id).values(
            "order_id"
        ).first()
        if not attempt_ref:
            raise PaymentReconciliationRequired(
                "Payment attempt no longer exists; manual reconciliation is required."
            )

        order = Order.objects.select_for_update().get(pk=attempt_ref["order_id"])
        attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
        provider_order_id = provider_order["id"]

        if attempt.provider_order_id and attempt.provider_order_id != provider_order_id:
            raise PaymentReconciliationRequired(
                "A different provider order is already associated with this attempt."
            )

        attempt.provider_order_id = provider_order_id
        attempt.reconciliation_state = PaymentAttempt.ReconciliationState.MATCHED
        attempt.reconciliation_checked_at = timezone.now()
        attempt.reconciliation_note = reconciliation_note[:255]

        if payment is not None:
            amount_refunded = payment.get("amount_refunded", 0)
            if (
                not isinstance(amount_refunded, int)
                or isinstance(amount_refunded, bool)
                or amount_refunded < 0
                or amount_refunded > attempt.amount_minor
            ):
                raise PaymentReconciliationRequired(
                    "Provider payment refund amount is invalid; manual reconciliation is required."
                )
            attempt.provider_payment_id = payment["id"]
            attempt.amount_refunded_minor = amount_refunded
            if amount_refunded >= attempt.amount_minor:
                attempt.status = PaymentAttempt.Status.REFUNDED
            elif amount_refunded:
                attempt.status = PaymentAttempt.Status.PARTIALLY_REFUNDED
            else:
                attempt.status = PaymentAttempt.Status.CAPTURED
            attempt.save(
                update_fields=[
                    "provider_order_id",
                    "provider_payment_id",
                    "amount_refunded_minor",
                    "status",
                    "reconciliation_state",
                    "reconciliation_checked_at",
                    "reconciliation_note",
                    "updated_at",
                ]
            )
            _set_order_payment_status(order)
        else:
            attempt.status = PaymentAttempt.Status.PENDING
            attempt.save(
                update_fields=[
                    "provider_order_id",
                    "status",
                    "reconciliation_state",
                    "reconciliation_checked_at",
                    "reconciliation_note",
                    "updated_at",
                ]
            )
            _set_order_payment_status(order)

        return attempt


def reconcile_razorpay_order_by_id(attempt_id, provider_order_id, reason):
    reason = str(reason).strip()
    if not reason or len(reason) > 200:
        raise PaymentNotEligible(
            "A manual reconciliation note of 1-200 characters is required."
        )
    if (
        not isinstance(provider_order_id, str)
        or not provider_order_id
        or len(provider_order_id) > 100
    ):
        raise PaymentNotEligible("A valid provider order ID is required.")

    try:
        attempt = PaymentAttempt.objects.select_related("order").get(
            pk=attempt_id
        )
    except PaymentAttempt.DoesNotExist as exc:
        raise PaymentNotEligible("Payment attempt was not found.") from exc

    if attempt.status != PaymentAttempt.Status.RECONCILIATION_REQUIRED:
        raise PaymentNotEligible(
            "Only an unresolved payment attempt can be manually reconciled."
        )
    if attempt.provider_order_id and attempt.provider_order_id != provider_order_id:
        raise PaymentNotEligible(
            "A different provider order is already associated with this attempt."
        )

    provider_order = fetch_razorpay_order(provider_order_id)
    if not _reconciled_order_matches(attempt, provider_order):
        raise PaymentReconciliationRequired(
            "The selected provider order does not match the attempt receipt, amount, and currency."
        )

    note = f"Manually matched after provider dashboard review: {reason}"
    provider_status = provider_order.get("status")
    if provider_status in {"created", "attempted"}:
        if provider_order.get("amount_paid", 0) not in (0, None):
            raise PaymentReconciliationRequired(
                "The provider order has an unexpected paid amount; manual review is required."
            )
        return _save_reconciled_order(
            attempt_id,
            provider_order,
            reconciliation_note=note,
        )

    if provider_status == "paid":
        payments = fetch_razorpay_order_payments(provider_order_id)
        payment_items = payments.get("items") if isinstance(payments, dict) else None
        captured = [
            item
            for item in payment_items or []
            if isinstance(item, dict)
            and item.get("order_id") == provider_order_id
            and item.get("status") == "captured"
            and item.get("captured") is True
            and item.get("amount") == attempt.amount_minor
            and item.get("currency") == attempt.currency
            and isinstance(item.get("id"), str)
            and item.get("id")
            and len(item["id"]) <= 100
        ]
        if len(captured) == 1:
            return _save_reconciled_order(
                attempt_id,
                provider_order,
                payment=captured[0],
                reconciliation_note=note,
            )

    raise PaymentReconciliationRequired(
        "The selected provider order state cannot be safely reconciled."
    )


def reconcile_razorpay_order_creation(attempt):
    attempt.refresh_from_db()
    if (
        attempt.provider_order_id
        and attempt.status != PaymentAttempt.Status.RECONCILIATION_REQUIRED
    ):
        return attempt
    if attempt.status not in [
        PaymentAttempt.Status.CREATED,
        PaymentAttempt.Status.RECONCILIATION_REQUIRED,
    ]:
        raise PaymentNotEligible(
            "This payment attempt does not require provider-order reconciliation."
        )

    try:
        collection = fetch_razorpay_orders_by_receipt(
            provider_order_receipt(attempt)
        )
    except RazorpayProviderError:
        _record_reconciliation_state(
            attempt.pk,
            PaymentAttempt.ReconciliationState.REQUIRED,
            "Provider lookup failed; no replacement order was created.",
        )
        raise

    items = collection.get("items") if isinstance(collection, dict) else None
    count = collection.get("count") if isinstance(collection, dict) else None
    if (
        not isinstance(items, list)
        or (isinstance(count, int) and count > len(items))
    ):
        _record_reconciliation_state(
            attempt.pk,
            PaymentAttempt.ReconciliationState.AMBIGUOUS,
            "Provider returned an incomplete order collection.",
        )
        raise PaymentReconciliationRequired(
            "Provider order lookup was incomplete; manual reconciliation is required."
        )

    candidates = [
        item
        for item in items
        if isinstance(item, dict)
        and item.get("receipt") == provider_order_receipt(attempt)
    ]
    if not candidates:
        state = (
            PaymentAttempt.ReconciliationState.NO_MATCH
            if not items
            else PaymentAttempt.ReconciliationState.AMBIGUOUS
        )
        note = (
            "No provider order currently matches the receipt."
            if not items
            else "Provider returned orders that did not match the receipt."
        )
        _record_reconciliation_state(attempt.pk, state, note)
        raise PaymentReconciliationRequired(
            "No unique provider order was found; do not retry with a new key. "
            "Use the reconciliation command after checking the provider dashboard."
        )

    if len(candidates) != 1 or not _reconciled_order_matches(
        attempt,
        candidates[0],
    ):
        _record_reconciliation_state(
            attempt.pk,
            PaymentAttempt.ReconciliationState.AMBIGUOUS,
            "Multiple or mismatched provider orders were returned.",
        )
        raise PaymentReconciliationRequired(
            "Provider order lookup was ambiguous; manual reconciliation is required."
        )

    provider_order = candidates[0]
    provider_status = provider_order.get("status")

    if provider_status in {"created", "attempted"}:
        if provider_order.get("amount_paid", 0) not in (0, None):
            _record_reconciliation_state(
                attempt.pk,
                PaymentAttempt.ReconciliationState.AMBIGUOUS,
                "Provider order has a nonzero paid amount but is not fully paid.",
            )
            raise PaymentReconciliationRequired(
                "Provider order has an unexpected paid amount; manual reconciliation is required."
            )
        return _save_reconciled_order(attempt.pk, provider_order)

    if provider_status == "paid":
        payments = fetch_razorpay_order_payments(provider_order["id"])
        payment_items = payments.get("items") if isinstance(payments, dict) else None
        if not isinstance(payment_items, list):
            payment_items = []
        captured = [
            item
            for item in payment_items
            if isinstance(item, dict)
            and item.get("order_id") == provider_order["id"]
            and item.get("status") == "captured"
            and item.get("captured") is True
            and item.get("amount") == attempt.amount_minor
            and item.get("currency") == attempt.currency
            and isinstance(item.get("id"), str)
        ]
        if len(captured) == 1:
            return _save_reconciled_order(
                attempt.pk,
                provider_order,
                payment=captured[0],
            )

    _record_reconciliation_state(
        attempt.pk,
        PaymentAttempt.ReconciliationState.AMBIGUOUS,
        "Provider order state could not be safely reconciled.",
    )
    raise PaymentReconciliationRequired(
        "Provider order state could not be safely reconciled; manual reconciliation is required."
    )


def confirm_provider_order_absent(attempt_id, reason):
    reason = str(reason).strip()
    if not reason or len(reason) > 255:
        raise PaymentNotEligible(
            "A manual reconciliation note of 1-255 characters is required."
        )

    with transaction.atomic():
        attempt_ref = PaymentAttempt.objects.filter(pk=attempt_id).values(
            "order_id"
        ).first()
        if not attempt_ref:
            raise PaymentNotEligible("Payment attempt was not found.")

        order = Order.objects.select_for_update().get(pk=attempt_ref["order_id"])
        attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
        if (
            attempt.status != PaymentAttempt.Status.RECONCILIATION_REQUIRED
            or attempt.reconciliation_state
            != PaymentAttempt.ReconciliationState.NO_MATCH
            or attempt.provider_order_id
        ):
            raise PaymentNotEligible(
                "Only an unresolved attempt with a successful no-match lookup can be confirmed absent."
            )
        if order_has_confirmed_payment(order):
            raise PaymentNotEligible(
                "An order with a confirmed payment cannot be marked as provider-order absent."
            )

        attempt.status = PaymentAttempt.Status.FAILED
        attempt.reconciliation_state = (
            PaymentAttempt.ReconciliationState.CONFIRMED_ABSENT
        )
        attempt.reconciliation_checked_at = timezone.now()
        attempt.reconciliation_note = reason
        attempt.save(
            update_fields=[
                "status",
                "reconciliation_state",
                "reconciliation_checked_at",
                "reconciliation_note",
                "updated_at",
            ]
        )
        _set_order_payment_status(order)

        return attempt


def initiate_razorpay_payment(order_id, buyer, idempotency_key):
    reconciliation_attempt = None

    with transaction.atomic():
        order = (
            Order.objects.select_for_update()
            .filter(pk=order_id, buyer=buyer)
            .first()
        )
        if order is None:
            raise Order.DoesNotExist

        if order.payment_method != "upi":
            raise PaymentNotEligible("Only UPI orders can use Razorpay.")
        if order.status not in ["pending", "accepted"]:
            raise PaymentNotEligible("This order is not eligible for payment.")
        if order_has_confirmed_payment(order):
            raise PaymentNotEligible("This order already has a confirmed payment.")
        if order.payment_status not in ["pending", "failed"]:
            raise PaymentNotEligible("This order is not eligible for payment.")

        try:
            amount_minor = amount_to_minor_units(order.total_amount)
        except ValueError as exc:
            raise PaymentNotEligible(str(exc)) from exc

        configuration = get_razorpay_configuration()
        existing_attempt = (
            PaymentAttempt.objects.select_for_update()
            .filter(order=order, idempotency_key=idempotency_key)
            .first()
        )
        if existing_attempt:
            if existing_attempt.status == PaymentAttempt.Status.FAILED:
                raise PaymentNotEligible(
                    "This idempotency key belongs to a failed attempt. Use a new key to retry."
                )
            if (
                existing_attempt.status
                != PaymentAttempt.Status.RECONCILIATION_REQUIRED
                and existing_attempt.provider_order_id
            ):
                if (
                    existing_attempt.amount_minor != amount_minor
                    or existing_attempt.currency != "INR"
                ):
                    raise PaymentNotEligible(
                        "The order total no longer matches its active payment attempt."
                    )
                return existing_attempt, configuration.key_id
            if existing_attempt.status in [
                PaymentAttempt.Status.CREATED,
                PaymentAttempt.Status.RECONCILIATION_REQUIRED,
            ]:
                existing_attempt.status = PaymentAttempt.Status.RECONCILIATION_REQUIRED
                existing_attempt.reconciliation_state = (
                    PaymentAttempt.ReconciliationState.REQUIRED
                )
                existing_attempt.save(
                    update_fields=[
                        "status",
                        "reconciliation_state",
                        "updated_at",
                    ]
                )
                reconciliation_attempt = existing_attempt
            else:
                raise PaymentInitiationInProgress(
                    "Payment initiation is already in progress."
                )

        if reconciliation_attempt is None:
            active_attempt = (
                PaymentAttempt.objects.select_for_update()
                .filter(order=order, status__in=ACTIVE_ATTEMPT_STATUSES)
                .order_by("-created_at", "-pk")
                .first()
            )
            if active_attempt:
                raise PaymentInitiationInProgress(
                    "An active payment attempt already exists. Retry it with its original idempotency key."
                )

            try:
                with transaction.atomic():
                    attempt = PaymentAttempt.objects.create(
                        order=order,
                        amount_minor=amount_minor,
                        currency="INR",
                        idempotency_key=idempotency_key,
                        status=PaymentAttempt.Status.CREATED,
                    )
            except IntegrityError:
                if PaymentAttempt.objects.filter(
                    order=order,
                    status__in=ACTIVE_ATTEMPT_STATUSES,
                ).exists():
                    raise PaymentInitiationInProgress(
                        "An active payment attempt already exists."
                    )
                raise

    if reconciliation_attempt is not None:
        return (
            reconcile_razorpay_order_creation(reconciliation_attempt),
            configuration.key_id,
        )

    try:
        provider_order = create_razorpay_order(attempt)
    except RazorpayProviderError as exc:
        if not exc.retryable:
            _mark_attempt_failed(attempt.pk)
        else:
            _record_reconciliation_state(
                attempt.pk,
                PaymentAttempt.ReconciliationState.REQUIRED,
                "Provider creation outcome is unknown; retry uses receipt lookup.",
            )
        raise

    provider_order_id = provider_order.get("id")
    if (
        not isinstance(provider_order_id, str)
        or not provider_order_id
        or len(provider_order_id) > 100
    ):
        _record_reconciliation_state(
            attempt.pk,
            PaymentAttempt.ReconciliationState.REQUIRED,
            "Provider response omitted its order ID; retry uses receipt lookup.",
        )
        raise RazorpayProviderError(
            "The provider response did not contain an order ID.",
            retryable=True,
        )

    response_matches_attempt = (
        provider_order.get("amount") == attempt.amount_minor
        and provider_order.get("currency") == attempt.currency
        and provider_order.get("status") == "created"
    )

    with transaction.atomic():
        locked_order = Order.objects.select_for_update().get(pk=attempt.order_id)
        locked_attempt = PaymentAttempt.objects.select_for_update().get(
            pk=attempt.pk,
            order=locked_order,
        )
        if locked_attempt.provider_order_id:
            if locked_attempt.provider_order_id != provider_order_id:
                raise RazorpayProviderError(
                    "A different provider order is already associated with this attempt."
                )
        else:
            locked_attempt.provider_order_id = provider_order_id
            locked_attempt.status = (
                PaymentAttempt.Status.PENDING
                if response_matches_attempt
                else PaymentAttempt.Status.RECONCILIATION_REQUIRED
            )
            if response_matches_attempt:
                locked_attempt.reconciliation_state = (
                    PaymentAttempt.ReconciliationState.NOT_REQUIRED
                )
                locked_attempt.reconciliation_checked_at = None
                locked_attempt.reconciliation_note = ""
            else:
                locked_attempt.reconciliation_state = (
                    PaymentAttempt.ReconciliationState.AMBIGUOUS
                )
                locked_attempt.reconciliation_checked_at = timezone.now()
                locked_attempt.reconciliation_note = (
                    "Provider order did not match the internal amount or currency."
                )
            locked_attempt.save(
                update_fields=[
                    "provider_order_id",
                    "status",
                    "reconciliation_state",
                    "reconciliation_checked_at",
                    "reconciliation_note",
                    "updated_at",
                ]
            )

        if not response_matches_attempt:
            _set_order_payment_status(locked_order)

    if not response_matches_attempt:
        raise PaymentReconciliationRequired(
            "The provider order did not match the internal order; manual reconciliation is required."
        )

    return locked_attempt, configuration.key_id


def _validate_provider_payment(payment, attempt, payment_id):
    if payment.get("id") != payment_id:
        raise PaymentVerificationError("The provider payment ID did not match.")
    if payment.get("order_id") != attempt.provider_order_id:
        raise PaymentVerificationError("The provider order ID did not match.")
    if payment.get("amount") != attempt.amount_minor:
        raise PaymentVerificationError("The provider payment amount did not match.")
    if payment.get("currency") != attempt.currency:
        raise PaymentVerificationError("The provider payment currency did not match.")
    amount_refunded = payment.get("amount_refunded", 0)
    if (
        not isinstance(amount_refunded, int)
        or isinstance(amount_refunded, bool)
        or amount_refunded < 0
        or amount_refunded > attempt.amount_minor
    ):
        raise PaymentVerificationError(
            "The provider refund amount was invalid."
        )
    if amount_refunded and payment.get("status") == "failed":
        raise PaymentVerificationError(
            "A failed provider payment cannot also have a refund."
        )


def verify_razorpay_payment(
    order_id,
    buyer,
    provider_order_id,
    payment_id,
    signature,
):
    attempt = (
        PaymentAttempt.objects.select_related("order")
        .filter(
            order_id=order_id,
            order__buyer=buyer,
            provider_order_id=provider_order_id,
        )
        .first()
    )
    if attempt is None:
        raise PaymentVerificationError(
            "The provider order does not belong to this order."
        )

    if not verify_checkout_signature(provider_order_id, payment_id, signature):
        raise PaymentVerificationError("The payment signature is invalid.")

    if (
        attempt.status == PaymentAttempt.Status.CAPTURED
        and attempt.provider_payment_id == payment_id
        and attempt.order.payment_status == "paid"
    ):
        return attempt

    payment = fetch_razorpay_payment(payment_id)
    _validate_provider_payment(payment, attempt, payment_id)
    provider_status = payment.get("status")
    amount_refunded = payment.get("amount_refunded", 0)

    if amount_refunded >= attempt.amount_minor:
        next_status = PaymentAttempt.Status.REFUNDED
    elif amount_refunded > 0:
        next_status = PaymentAttempt.Status.PARTIALLY_REFUNDED
    elif provider_status == "captured" and payment.get("captured") is True:
        next_status = PaymentAttempt.Status.CAPTURED
    elif provider_status == "refunded":
        raise PaymentVerificationError(
            "The provider marked this payment refunded without a refund amount."
        )
    elif provider_status == "failed":
        next_status = PaymentAttempt.Status.FAILED
    elif provider_status == "authorized":
        next_status = PaymentAttempt.Status.AUTHORIZED
    else:
        next_status = PaymentAttempt.Status.PENDING

    with transaction.atomic():
        order = Order.objects.select_for_update().get(
            pk=order_id,
            buyer=buyer,
        )
        locked_attempt = PaymentAttempt.objects.select_for_update().get(
            pk=attempt.pk,
            order=order,
        )

        if locked_attempt.status in CAPTURED_ATTEMPT_STATUSES:
            if locked_attempt.provider_payment_id != payment_id:
                raise PaymentVerificationError(
                    "A different payment is already recorded for this attempt."
                )

        if next_status in [
            PaymentAttempt.Status.CAPTURED,
            PaymentAttempt.Status.PARTIALLY_REFUNDED,
            PaymentAttempt.Status.REFUNDED,
        ]:
            effective_refunded_amount = max(
                locked_attempt.amount_refunded_minor,
                amount_refunded,
            )
            locked_attempt.provider_payment_id = payment_id
            locked_attempt.amount_refunded_minor = effective_refunded_amount
            if effective_refunded_amount >= locked_attempt.amount_minor:
                locked_attempt.status = PaymentAttempt.Status.REFUNDED
            elif effective_refunded_amount > 0:
                locked_attempt.status = PaymentAttempt.Status.PARTIALLY_REFUNDED
            else:
                locked_attempt.status = PaymentAttempt.Status.CAPTURED
            locked_attempt.save(
                update_fields=[
                    "provider_payment_id",
                    "amount_refunded_minor",
                    "status",
                    "updated_at",
                ]
            )
            _set_order_payment_status(order)
        elif next_status == PaymentAttempt.Status.FAILED:
            if locked_attempt.status not in [
                PaymentAttempt.Status.CAPTURED,
                PaymentAttempt.Status.PARTIALLY_REFUNDED,
                PaymentAttempt.Status.REFUNDED,
            ]:
                locked_attempt.status = PaymentAttempt.Status.FAILED
                locked_attempt.save(update_fields=["status", "updated_at"])
                _set_order_payment_status(order)
        elif locked_attempt.status not in [
            PaymentAttempt.Status.CAPTURED,
            PaymentAttempt.Status.PARTIALLY_REFUNDED,
            PaymentAttempt.Status.FAILED,
            PaymentAttempt.Status.REFUNDED,
        ]:
            locked_attempt.status = next_status
            locked_attempt.save(update_fields=["status", "updated_at"])
            _set_order_payment_status(order)

        return locked_attempt


def _apply_refund_webhook(order, attempt, event_type, refund_entity):
    refund_id = refund_entity.get("id")
    payment_id = refund_entity.get("payment_id")
    amount = refund_entity.get("amount")
    currency = refund_entity.get("currency")
    provider_status = refund_entity.get("status")

    if not isinstance(refund_id, str) or not refund_id or len(refund_id) > 100:
        return "Webhook refund ID is invalid."
    if payment_id != attempt.provider_payment_id:
        return "Webhook refund payment ID did not match the captured payment."
    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
        or amount > attempt.amount_minor
    ):
        return "Webhook refund amount is invalid."
    if currency != attempt.currency:
        return "Webhook refund currency did not match."

    if event_type == "refund.processed" and provider_status != "processed":
        return "Processed refund webhook state is invalid."
    if event_type == "refund.failed" and provider_status != "failed":
        return "Failed refund webhook state is invalid."
    if event_type == "refund.created" and provider_status not in {
        "created",
        "pending",
        "processed",
        "failed",
    }:
        return "Created refund webhook state is invalid."

    target_status = {
        "created": PaymentRefund.Status.PENDING,
        "pending": PaymentRefund.Status.PENDING,
        "processed": PaymentRefund.Status.PROCESSED,
        "failed": PaymentRefund.Status.FAILED,
    }[provider_status]

    refund = (
        PaymentRefund.objects.select_for_update()
        .filter(provider_refund_id=refund_id)
        .first()
    )
    if refund and (
        refund.payment_attempt_id != attempt.pk
        or refund.amount_minor != amount
        or refund.currency != currency
    ):
        return "Refund ID was reused with different payment details."

    prior_processed_amount = sum(
        amount_minor
        for refund_status, amount_minor in attempt.refunds.values_list(
            "status",
            "amount_minor",
        )
        if refund_status == PaymentRefund.Status.PROCESSED
    )
    already_processed = bool(
        refund and refund.status == PaymentRefund.Status.PROCESSED
    )

    if already_processed:
        next_status = PaymentRefund.Status.PROCESSED
    elif target_status == PaymentRefund.Status.PROCESSED:
        next_status = PaymentRefund.Status.PROCESSED
    elif refund and refund.status == PaymentRefund.Status.FAILED:
        next_status = PaymentRefund.Status.FAILED
    else:
        next_status = target_status

    resulting_refunded_amount = prior_processed_amount
    if next_status == PaymentRefund.Status.PROCESSED and not already_processed:
        resulting_refunded_amount += amount
    if resulting_refunded_amount > attempt.amount_minor:
        return "Processed refunds exceed the captured payment amount."

    if refund is None:
        refund = PaymentRefund(
            payment_attempt=attempt,
            provider_refund_id=refund_id,
            amount_minor=amount,
            currency=currency,
        )
    refund.status = next_status
    if next_status == PaymentRefund.Status.PROCESSED and refund.processed_at is None:
        refund.processed_at = timezone.now()
    refund.save()

    attempt.amount_refunded_minor = max(
        attempt.amount_refunded_minor,
        resulting_refunded_amount,
    )
    if attempt.amount_refunded_minor >= attempt.amount_minor:
        attempt.status = PaymentAttempt.Status.REFUNDED
    elif attempt.amount_refunded_minor > 0:
        attempt.status = PaymentAttempt.Status.PARTIALLY_REFUNDED
    attempt.save(
        update_fields=[
            "amount_refunded_minor",
            "status",
            "updated_at",
        ]
    )
    _set_order_payment_status(order)
    return None


def process_razorpay_webhook(raw_body, signature, provider_event_id):
    if not signature or not verify_webhook_signature(raw_body, signature):
        raise WebhookProcessingError("Webhook signature is invalid.")
    if not provider_event_id:
        raise WebhookProcessingError("Webhook event ID is required.")
    if len(provider_event_id) > 128:
        raise WebhookProcessingError("Webhook event ID is invalid.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise WebhookProcessingError("Webhook body is not valid JSON.") from exc

    if not isinstance(payload, dict):
        raise WebhookProcessingError("Webhook body must be a JSON object.")

    event_type = payload.get("event")
    if not isinstance(event_type, str) or not event_type:
        raise WebhookProcessingError("Webhook event type is missing.")

    payload_digest = hashlib.sha256(raw_body).hexdigest()
    processing_error = None
    result = "processed"

    with transaction.atomic():
        event, _ = PaymentWebhookEvent.objects.get_or_create(
            gateway=PaymentWebhookEvent.Gateway.RAZORPAY,
            provider_event_id=provider_event_id,
            defaults={
                "event_type": event_type,
                "payload_sha256": payload_digest,
            },
        )
        event = PaymentWebhookEvent.objects.select_for_update().get(pk=event.pk)

        if event.payload_sha256 != payload_digest:
            raise WebhookProcessingError(
                "Webhook event ID was reused with a different payload."
            )
        if event.processing_status == PaymentWebhookEvent.ProcessingStatus.PROCESSED:
            return "duplicate"

        supported_events = {
            "payment.captured",
            "payment.failed",
            "refund.created",
            "refund.processed",
            "refund.failed",
        }
        if event_type not in supported_events:
            event.processing_status = PaymentWebhookEvent.ProcessingStatus.PROCESSED
            event.processed_at = timezone.now()
            event.save(update_fields=["processing_status", "processed_at"])
            return "ignored"

        webhook_payload = payload.get("payload")
        is_refund_event = event_type.startswith("refund.")
        entity_data = (
            webhook_payload.get("refund" if is_refund_event else "payment")
            if isinstance(webhook_payload, dict)
            else None
        )
        entity = (
            entity_data.get("entity")
            if isinstance(entity_data, dict)
            else None
        )
        if not isinstance(entity, dict):
            processing_error = (
                "Webhook refund entity is missing."
                if is_refund_event
                else "Webhook payment entity is missing."
            )
        elif is_refund_event:
            payment_id = entity.get("payment_id")
            attempt_ref = (
                PaymentAttempt.objects.filter(
                    gateway=PaymentAttempt.Gateway.RAZORPAY,
                    provider_payment_id=payment_id,
                )
                .values("id", "order_id")
                .first()
                if isinstance(payment_id, str)
                else None
            )
            if attempt_ref is None:
                processing_error = "No captured payment matches this refund."
            else:
                order = Order.objects.select_for_update().get(
                    pk=attempt_ref["order_id"]
                )
                attempt = PaymentAttempt.objects.select_for_update().get(
                    pk=attempt_ref["id"],
                    order=order,
                )
                processing_error = _apply_refund_webhook(
                    order,
                    attempt,
                    event_type,
                    entity,
                )
        else:
            provider_order_id = entity.get("order_id")
            payment_id = entity.get("id")
            attempt_ref = (
                PaymentAttempt.objects.filter(
                    gateway=PaymentAttempt.Gateway.RAZORPAY,
                    provider_order_id=provider_order_id,
                )
                .values("id", "order_id")
                .first()
                if isinstance(provider_order_id, str)
                else None
            )

            if attempt_ref is None:
                processing_error = "No matching payment attempt was found."
            else:
                order = Order.objects.select_for_update().get(
                    pk=attempt_ref["order_id"]
                )
                attempt = PaymentAttempt.objects.select_for_update().get(
                    pk=attempt_ref["id"],
                    order=order,
                )

                if (
                    not isinstance(payment_id, str)
                    or not payment_id
                    or len(payment_id) > 100
                ):
                    processing_error = "Webhook payment ID is invalid."
                elif entity.get("amount") != attempt.amount_minor:
                    processing_error = "Webhook payment amount did not match."
                elif entity.get("currency") != attempt.currency:
                    processing_error = "Webhook payment currency did not match."
                elif entity.get("order_id") != attempt.provider_order_id:
                    processing_error = "Webhook provider order ID did not match."
                elif event_type == "payment.captured" and (
                    entity.get("status") != "captured"
                    or entity.get("captured") is not True
                ):
                    processing_error = "Captured webhook state is invalid."
                elif event_type == "payment.captured":
                    if (
                        attempt.provider_payment_id
                        and attempt.provider_payment_id != payment_id
                    ):
                        processing_error = (
                            "A different payment is already recorded for this attempt."
                        )
                    else:
                        attempt.provider_payment_id = payment_id
                        if attempt.status not in [
                            PaymentAttempt.Status.PARTIALLY_REFUNDED,
                            PaymentAttempt.Status.REFUNDED,
                        ]:
                            attempt.status = PaymentAttempt.Status.CAPTURED
                        attempt.save(
                            update_fields=[
                                "provider_payment_id",
                                "status",
                                "updated_at",
                            ]
                        )
                        _set_order_payment_status(order)
                elif attempt.status not in [
                    PaymentAttempt.Status.CAPTURED,
                    PaymentAttempt.Status.PARTIALLY_REFUNDED,
                    PaymentAttempt.Status.REFUNDED,
                ]:
                    attempt.status = PaymentAttempt.Status.FAILED
                    attempt.save(update_fields=["status", "updated_at"])
                    _set_order_payment_status(order)

        if processing_error:
            event.processing_status = PaymentWebhookEvent.ProcessingStatus.FAILED
            event.save(update_fields=["processing_status"])
            result = "failed"
        else:
            event.processing_status = PaymentWebhookEvent.ProcessingStatus.PROCESSED
            event.processed_at = timezone.now()
            event.save(update_fields=["processing_status", "processed_at"])

    if result == "failed":
        raise WebhookProcessingError(processing_error, status_code=400)

    return result
