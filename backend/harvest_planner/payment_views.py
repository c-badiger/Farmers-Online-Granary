
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .permissions import IsCustomer

from .payment_services import (
    initiate_harvest_booking_payment,
    verify_harvest_booking_payment,
    get_harvest_booking_payment_status,
)

from orders.payment_services import (
    PaymentFlowError,
    RazorpayProviderError,
)


class HarvestBookingPaymentInitiateView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        idempotency_key = request.headers.get("Idempotency-Key")

        try:
            attempt, key_id = initiate_harvest_booking_payment(
                booking_id=pk,
                customer=request.user.profile,
                idempotency_key=idempotency_key,
            )

            return Response({
                "booking_id": attempt.booking_id,
                "payment_attempt_id": attempt.pk,
                "razorpay_order_id": attempt.provider_order_id,
                "amount": attempt.amount_minor,
                "currency": attempt.currency,
                "key_id": key_id,
                "status": attempt.status,
            })

        except PaymentFlowError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except RazorpayProviderError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class HarvestBookingPaymentVerifyView(APIView):
    permission_classes = [IsCustomer]

    def post(self, request, pk):
        provider_order_id = request.data.get("razorpay_order_id")
        payment_id = request.data.get("razorpay_payment_id")
        signature = request.data.get("razorpay_signature")

        if not all([provider_order_id, payment_id, signature]):
            return Response(
                {
                    "detail": (
                        "razorpay_order_id, razorpay_payment_id "
                        "and razorpay_signature are required."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            attempt = verify_harvest_booking_payment(
                booking_id=pk,
                customer=request.user.profile,
                provider_order_id=provider_order_id,
                payment_id=payment_id,
                signature=signature,
            )

            return Response({
                "booking_id": attempt.booking_id,
                "payment_attempt_id": attempt.pk,
                "payment_status": attempt.status,
                "amount_minor": attempt.amount_minor,
                "currency": attempt.currency,
            })

        except PaymentFlowError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except RazorpayProviderError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class HarvestBookingPaymentStatusView(APIView):
    permission_classes = [IsCustomer]

    def get(self, request, pk):
        try:
            attempt = get_harvest_booking_payment_status(
                booking_id=pk,
                customer=request.user.profile,
            )

            if attempt is None:
                return Response({
                    "booking_id": pk,
                    "payment_status": "unpaid",
                    "paid": False,
                })

            paid = attempt.status in [
                "captured",
                "partially_refunded",
            ]

            return Response({
                "booking_id": pk,
                "payment_attempt_id": attempt.pk,
                "payment_status": attempt.status,
                "amount_minor": attempt.amount_minor,
                "currency": attempt.currency,
                "paid": paid,
            })

        except PaymentFlowError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )
