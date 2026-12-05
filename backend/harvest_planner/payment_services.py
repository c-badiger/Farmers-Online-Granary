
from django.db import transaction

from .models import HarvestBooking, HarvestBookingPaymentAttempt

from orders.payment_services import (
    PaymentNotEligible,
    PaymentReconciliationRequired,
    PaymentVerificationError,
    RazorpayProviderError,
    _razorpay_request,
    amount_to_minor_units,
    fetch_razorpay_orders_by_receipt,
    fetch_razorpay_payment,
    get_razorpay_configuration,
    verify_checkout_signature,
)


ACTIVE_STATUSES = [
    HarvestBookingPaymentAttempt.Status.CREATED,
    HarvestBookingPaymentAttempt.Status.PENDING,
    HarvestBookingPaymentAttempt.Status.AUTHORIZED,
    HarvestBookingPaymentAttempt.Status.RECONCILIATION_REQUIRED,
]

PAID_STATUSES = [
    HarvestBookingPaymentAttempt.Status.CAPTURED,
    HarvestBookingPaymentAttempt.Status.PARTIALLY_REFUNDED,
    HarvestBookingPaymentAttempt.Status.REFUNDED,
]


def _booking_receipt(attempt):
    return f"fog-hb-{attempt.pk}"


def _mark_booking_order_placed(booking, attempt):
    """
    Mark the booking as an order only after Razorpay confirms
    that the payment has been captured.
    """
    if (
        attempt.status == HarvestBookingPaymentAttempt.Status.CAPTURED
        and booking.delivery_status == "not_placed"
    ):
        booking.delivery_status = "order_placed"
        booking.save(
            update_fields=["delivery_status", "updated_at"]
        )


def _validate_provider_payment(payment, attempt, payment_id):
    if payment.get("id") != payment_id:
        raise PaymentVerificationError(
            "The provider payment ID did not match."
        )

    if payment.get("order_id") != attempt.provider_order_id:
        raise PaymentVerificationError(
            "The provider order ID did not match."
        )

    if payment.get("amount") != attempt.amount_minor:
        raise PaymentVerificationError(
            "The provider payment amount did not match."
        )

    if payment.get("currency") != attempt.currency:
        raise PaymentVerificationError(
            "The provider payment currency did not match."
        )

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
            "A failed payment cannot also have a refund."
        )

    return amount_refunded


def _find_existing_provider_order(attempt):
    try:
        result = fetch_razorpay_orders_by_receipt(
            _booking_receipt(attempt)
        )
    except RazorpayProviderError:
        raise

    items = result.get("items", [])

    if not isinstance(items, list):
        raise PaymentReconciliationRequired(
            "Could not safely verify the existing Razorpay order."
        )

    for provider_order in items:
        if (
            isinstance(provider_order, dict)
            and provider_order.get("receipt") == _booking_receipt(attempt)
        ):
            return provider_order

    return None


def _save_provider_order(attempt, provider_order):
    provider_order_id = provider_order.get("id")

    response_matches_attempt = (
        isinstance(provider_order_id, str)
        and bool(provider_order_id)
        and provider_order.get("amount") == attempt.amount_minor
        and provider_order.get("currency") == attempt.currency
        and provider_order.get("status") == "created"
    )

    if isinstance(provider_order_id, str) and provider_order_id:
        attempt.provider_order_id = provider_order_id

    if response_matches_attempt:
        attempt.status = HarvestBookingPaymentAttempt.Status.PENDING
    else:
        attempt.status = (
            HarvestBookingPaymentAttempt.Status.RECONCILIATION_REQUIRED
        )

    attempt.save(
        update_fields=[
            "provider_order_id",
            "status",
            "updated_at",
        ]
    )

    if not response_matches_attempt:
        raise PaymentReconciliationRequired(
            "The Razorpay order did not match the booking amount or currency. "
            "Payment requires reconciliation."
        )

    return attempt


def _create_provider_order(attempt):
    if (
        attempt.status
        == HarvestBookingPaymentAttempt.Status.RECONCILIATION_REQUIRED
    ):
        existing_order = _find_existing_provider_order(attempt)

        if existing_order is None:
            raise PaymentReconciliationRequired(
                "The previous Razorpay request has an uncertain outcome. "
                "No new payment order was created. Reconciliation is required."
            )

        return _save_provider_order(attempt, existing_order)

    try:
        provider_order = _razorpay_request(
            "POST",
            "orders",
            {
                "amount": attempt.amount_minor,
                "currency": attempt.currency,
                "receipt": _booking_receipt(attempt),
                "notes": {
                    "harvest_booking_id": str(attempt.booking_id),
                    "payment_attempt_id": str(attempt.pk),
                },
            },
        )
    except RazorpayProviderError as exc:
        if exc.retryable:
            attempt.status = (
                HarvestBookingPaymentAttempt.Status.RECONCILIATION_REQUIRED
            )
        else:
            attempt.status = HarvestBookingPaymentAttempt.Status.FAILED

        attempt.save(update_fields=["status", "updated_at"])
        raise

    return _save_provider_order(attempt, provider_order)


def initiate_harvest_booking_payment(
    booking_id,
    customer,
    idempotency_key,
):
    if (
        not isinstance(idempotency_key, str)
        or not idempotency_key.strip()
        or len(idempotency_key) > 100
    ):
        raise PaymentNotEligible(
            "A valid Idempotency-Key header is required."
        )

    configuration = get_razorpay_configuration()

    with transaction.atomic():
        try:
            booking = HarvestBooking.objects.select_for_update().get(
                pk=booking_id,
                customer=customer,
            )
        except HarvestBooking.DoesNotExist:
            raise PaymentNotEligible(
                "Booking not found."
            )

        if booking.status != "accepted":
            raise PaymentNotEligible(
                "Payment is available only after the farmer accepts the booking."
            )

        if booking.total_amount is None or booking.total_amount <= 0:
            raise PaymentNotEligible(
                "This booking does not have a valid payment amount."
            )

        existing_key_attempt = (
            HarvestBookingPaymentAttempt.objects.filter(
                idempotency_key=idempotency_key
            ).first()
        )

        if existing_key_attempt is not None:
            if existing_key_attempt.booking_id != booking.id:
                raise PaymentNotEligible(
                    "This idempotency key belongs to another booking."
                )

            if existing_key_attempt.status in PAID_STATUSES:
                raise PaymentNotEligible(
                    "This booking has already been paid."
                )

            attempt = existing_key_attempt

        else:
            paid_attempt_exists = (
                HarvestBookingPaymentAttempt.objects.filter(
                    booking=booking,
                    status__in=PAID_STATUSES,
                ).exists()
            )

            if paid_attempt_exists:
                raise PaymentNotEligible(
                    "This booking has already been paid."
                )

            attempt = (
                HarvestBookingPaymentAttempt.objects.filter(
                    booking=booking,
                    status__in=ACTIVE_STATUSES,
                ).first()
            )

            if attempt is None:
                try:
                    amount_minor = amount_to_minor_units(
                        booking.total_amount,
                        "INR",
                    )
                except ValueError as exc:
                    raise PaymentNotEligible(str(exc)) from exc

                attempt = HarvestBookingPaymentAttempt.objects.create(
                    booking=booking,
                    amount_minor=amount_minor,
                    currency="INR",
                    idempotency_key=idempotency_key,
                )

        if attempt.status in PAID_STATUSES:
            raise PaymentNotEligible(
                "This booking has already been paid."
            )

        if attempt.provider_order_id:
            return attempt, configuration.key_id

        attempt = _create_provider_order(attempt)

        return attempt, configuration.key_id


def verify_harvest_booking_payment(
    booking_id,
    customer,
    provider_order_id,
    payment_id,
    signature,
):
    with transaction.atomic():
        try:
            booking = HarvestBooking.objects.select_for_update().get(
                pk=booking_id,
                customer=customer,
            )
        except HarvestBooking.DoesNotExist:
            raise PaymentVerificationError(
                "Booking not found."
            )

        if booking.status != "accepted":
            raise PaymentNotEligible(
                "This booking is not eligible for payment."
            )

        attempt = (
            HarvestBookingPaymentAttempt.objects.select_for_update()
            .filter(
                booking=booking,
                provider_order_id=provider_order_id,
            )
            .first()
        )

        if attempt is None:
            raise PaymentVerificationError(
                "The Razorpay order does not belong to this booking."
            )

        if (
            attempt.status in PAID_STATUSES
            and attempt.provider_payment_id == payment_id
        ):
            _mark_booking_order_placed(booking, attempt)
            return attempt

        if not verify_checkout_signature(
            provider_order_id,
            payment_id,
            signature,
        ):
            raise PaymentVerificationError(
                "The payment signature is invalid."
            )

        payment = fetch_razorpay_payment(payment_id)

        amount_refunded = _validate_provider_payment(
            payment,
            attempt,
            payment_id,
        )

        provider_status = payment.get("status")

        if amount_refunded >= attempt.amount_minor:
            next_status = HarvestBookingPaymentAttempt.Status.REFUNDED

        elif amount_refunded > 0:
            next_status = (
                HarvestBookingPaymentAttempt.Status.PARTIALLY_REFUNDED
            )

        elif provider_status == "captured" and payment.get("captured") is True:
            next_status = HarvestBookingPaymentAttempt.Status.CAPTURED

        elif provider_status == "refunded":
            raise PaymentVerificationError(
                "The provider marked this payment refunded without a refund amount."
            )

        elif provider_status == "failed":
            next_status = HarvestBookingPaymentAttempt.Status.FAILED

        elif provider_status == "authorized":
            next_status = HarvestBookingPaymentAttempt.Status.AUTHORIZED

        else:
            next_status = HarvestBookingPaymentAttempt.Status.PENDING

        if attempt.status in PAID_STATUSES:
            if attempt.provider_payment_id != payment_id:
                raise PaymentVerificationError(
                    "A different payment is already recorded for this attempt."
                )

        if next_status in PAID_STATUSES:
            attempt.provider_payment_id = payment_id
            attempt.amount_refunded_minor = max(
                attempt.amount_refunded_minor,
                amount_refunded,
            )

            if attempt.amount_refunded_minor >= attempt.amount_minor:
                attempt.status = (
                    HarvestBookingPaymentAttempt.Status.REFUNDED
                )
            elif attempt.amount_refunded_minor > 0:
                attempt.status = (
                    HarvestBookingPaymentAttempt.Status.PARTIALLY_REFUNDED
                )
            else:
                attempt.status = HarvestBookingPaymentAttempt.Status.CAPTURED

            attempt.save(
                update_fields=[
                    "provider_payment_id",
                    "amount_refunded_minor",
                    "status",
                    "updated_at",
                ]
            )

        elif next_status == HarvestBookingPaymentAttempt.Status.FAILED:
            if attempt.status not in PAID_STATUSES:
                attempt.provider_payment_id = payment_id
                attempt.status = next_status
                attempt.save(
                    update_fields=[
                        "provider_payment_id",
                        "status",
                        "updated_at",
                    ]
                )

        elif attempt.status not in PAID_STATUSES and (
            attempt.status != HarvestBookingPaymentAttempt.Status.FAILED
        ):
            attempt.provider_payment_id = payment_id
            attempt.status = next_status
            attempt.save(
                update_fields=[
                    "provider_payment_id",
                    "status",
                    "updated_at",
                ]
            )

        _mark_booking_order_placed(booking, attempt)

        return attempt


def get_harvest_booking_payment_status(booking_id, customer):
    try:
        booking = HarvestBooking.objects.get(
            pk=booking_id,
            customer=customer,
        )
    except HarvestBooking.DoesNotExist:
        raise PaymentNotEligible(
            "Booking not found."
        )

    return (
        HarvestBookingPaymentAttempt.objects.filter(
            booking=booking,
        )
        .order_by("-created_at")
        .first()
    )
