
import hashlib
import json
import uuid
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework import status

from .models import Order, OrderItem
from .serializers import (
    OrderSerializer,
    PaymentAttemptStatusSerializer,
    RazorpayVerificationSerializer,
)

from accounts.models import UserProfile
from products.models import Product
from products.quantity import convert_quantity, validate_order_quantity
from django.core.exceptions import ImproperlyConfigured

from .payment_services import (
    PaymentInitiationInProgress,
    PaymentNotEligible,
    PaymentReconciliationRequired,
    PaymentVerificationError,
    RazorpayProviderError,
    WebhookProcessingError,
    initiate_razorpay_payment,
    order_has_confirmed_payment,
    order_has_payment_in_progress,
    process_razorpay_webhook,
    verify_razorpay_payment,
)


def _quantity_for_current_stock_unit(order_item, product):
    source_unit = order_item.quantity_unit or product.unit
    try:
        return convert_quantity(
            order_item.quantity,
            source_unit,
            product.unit,
        )
    except ValueError as error:
        raise ValidationError(
            {
                "quantity": (
                    "Stock cannot be restored because the product changed "
                    "between piece and weight units."
                )
            }
        ) from error


class OrderCreateView(generics.CreateAPIView):

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):

        profile = request.user.profile

        if profile.role != "customer":
            raise PermissionDenied("Only customers can place orders.")

        raw_idempotency_key = request.headers.get("Idempotency-Key")
        try:
            idempotency_key = (
                uuid.UUID(raw_idempotency_key) if raw_idempotency_key else None
            )
        except (ValueError, TypeError, AttributeError):
            raise ValidationError(
                {"idempotency_key": "Provide a valid UUID idempotency key."}
            )

        items_data = request.data.get("items", [])

        address_data = {
            "delivery_name": request.data.get("delivery_name"),
            "delivery_mobile": request.data.get("delivery_mobile"),
            "address_line": request.data.get("address_line"),
            "village": request.data.get("village"),
            "taluk": request.data.get("taluk"),
            "district": request.data.get("district"),
            "state": request.data.get("state", "Karnataka"),
            "pincode": request.data.get("pincode"),
        }

        missing_fields = [
            field
            for field, value in address_data.items()
            if value is None or not str(value).strip()
        ]

        if missing_fields:
            raise ValidationError(
                {field: "This field is required." for field in missing_fields}
            )

        if (
            len(address_data["delivery_mobile"]) != 10
            or not address_data["delivery_mobile"].isdigit()
        ):
            raise ValidationError(
                {"delivery_mobile": "Enter a valid 10-digit mobile number."}
            )

        if not address_data["pincode"].isdigit() or len(address_data["pincode"]) != 6:
            raise ValidationError(
                {"pincode": "Enter a valid 6-digit PIN code."}
            )

        payment_method = request.data.get("payment_method", "cod")

        if payment_method not in ["cod", "upi"]:
            raise ValidationError(
                {"payment_method": "Choose COD or UPI."}
            )

        if not items_data:
            raise ValidationError(
                {"items": "Your order must contain at least one product."}
            )

        request_fingerprint = hashlib.sha256(
            json.dumps(
                {
                    "address": address_data,
                    "payment_method": payment_method,
                    "items": items_data,
                },
                sort_keys=True,
                separators=(",", ":"),
                default=str,
            ).encode("utf-8")
        ).hexdigest()

        delivery_charge = Decimal("0.00")

        with transaction.atomic():
            if idempotency_key:
                profile = UserProfile.objects.select_for_update().get(
                    pk=profile.pk
                )
                existing_order = Order.objects.filter(
                    buyer=profile,
                    checkout_idempotency_key=idempotency_key,
                ).first()

                if existing_order:
                    if existing_order.checkout_request_hash != request_fingerprint:
                        raise ValidationError(
                            {
                                "idempotency_key": (
                                    "This key was already used for a different order."
                                )
                            }
                        )

                    return Response(
                        self.get_serializer(existing_order).data,
                        status=200,
                    )

            order = Order.objects.create(
                buyer=profile,
                **address_data,
                payment_method=payment_method,
                payment_status="pending",
                delivery_charge=delivery_charge,
                checkout_idempotency_key=idempotency_key,
                checkout_request_hash=(
                    request_fingerprint if idempotency_key else ""
                ),
            )

            total_amount = Decimal("0.00")

            for item_data in items_data:

                product_id = item_data.get("product")
                quantity = item_data.get("quantity")

                if not product_id or quantity is None:
                    raise ValidationError(
                        "Each item must contain a product ID and quantity."
                    )

                try:
                    quantity = Decimal(str(quantity))
                except Exception:
                    raise ValidationError(
                        "Quantity must be a valid number."
                    )

                if not quantity.is_finite() or quantity <= 0:
                    raise ValidationError(
                        "Quantity must be greater than zero."
                    )

                try:
                    product = Product.objects.select_for_update().get(
                        id=product_id,
                        is_available=True,
                    )
                except Product.DoesNotExist:
                    raise ValidationError(
                        f"Product {product_id} is unavailable."
                    )

                submitted_unit = item_data.get("unit")
                if submitted_unit and submitted_unit != product.unit:
                    raise ValidationError(
                        {
                            f"product_{product_id}": (
                                "The product selling unit changed. Refresh your "
                                "cart before placing the order."
                            )
                        }
                    )

                if product.seller == profile:
                    raise ValidationError(
                        "You cannot order your own product."
                    )

                try:
                    validate_order_quantity(quantity, product.unit)
                except ValueError as error:
                    raise ValidationError(
                        {f"product_{product_id}": str(error)}
                    )

                if quantity > product.quantity:
                    raise ValidationError(
                        f"Insufficient stock for {product.name}. "
                        f"Available: {product.quantity}"
                    )

                item_total = product.price * quantity

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    seller=product.seller,
                    quantity=quantity,
                    quantity_unit=product.unit,
                    unit_price=product.price,
                )

                product.quantity -= quantity

                if product.quantity == 0:
                    product.is_available = False

                product.save()

                total_amount += item_total

            order.total_amount = total_amount + delivery_charge
            order.save()

        serializer = self.get_serializer(order)

        return Response(serializer.data, status=201)


class FarmerIncomingOrdersView(generics.ListAPIView):

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        profile = self.request.user.profile

        if profile.role != "farmer":
            raise PermissionDenied(
                "Only farmers can view incoming orders."
            )

        order_ids = (
            OrderItem.objects.filter(seller=profile)
            .values_list("order_id", flat=True)
            .distinct()
        )

        return Order.objects.filter(id__in=order_ids).prefetch_related(
            "items__product", "items__seller"
        )


class CustomerOrderHistoryView(generics.ListAPIView):

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):

        profile = self.request.user.profile

        if profile.role != "customer":
            raise PermissionDenied(
                "Only customers can view their order history."
            )

        return (
            Order.objects.filter(buyer=profile)
            .prefetch_related("items__product", "items__seller")
            .order_by("-created_at")
        )


class FarmerOrderStatusView(APIView):

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):

        profile = request.user.profile

        if profile.role != "farmer":
            raise PermissionDenied(
                "Only farmers can update order status."
            )

        order_id = get_object_or_404(
            OrderItem.objects.filter(seller=profile).only("order_id"),
            pk=pk,
        ).order_id
        order = get_object_or_404(
            Order.objects.select_for_update(),
            pk=order_id,
        )
        order_item = get_object_or_404(
            OrderItem.objects.select_for_update(),
            pk=pk,
            seller=profile,
            order=order,
        )

        new_status = request.data.get("status")

        if new_status not in ["accepted", "rejected", "completed"]:
            raise ValidationError(
                "Status must be accepted, rejected, or completed."
            )

        if new_status == "rejected" and order_has_confirmed_payment(order):
            raise ValidationError(
                "This order has a confirmed payment and cannot be rejected "
                "until a refund is processed."
            )
        if new_status == "rejected" and order_has_payment_in_progress(order):
            raise ValidationError(
                "This order has a payment in progress and cannot be rejected "
                "or have its stock restored yet."
            )

        # Accept or reject only pending items
        if new_status in ["accepted", "rejected"]:

            if order_item.status != "pending":
                raise ValidationError(
                    "This order item has already been processed."
                )

        # Complete only previously accepted items
        elif new_status == "completed":

            if order_item.status != "accepted":
                raise ValidationError(
                    "Only accepted order items can be marked as completed."
                )

        # Restore stock when the farmer rejects an item
        if new_status == "rejected":

            product = Product.objects.select_for_update().get(
                pk=order_item.product_id
            )

            product.quantity += _quantity_for_current_stock_unit(
                order_item,
                product,
            )
            product.is_available = True

            product.save(
                update_fields=["quantity", "is_available"]
            )

        # Update individual item
        order_item.status = new_status
        order_item.save(update_fields=["status"])

        # Recalculate overall order status
        item_statuses = list(
            order.items.values_list("status", flat=True)
        )

        if all(status == "completed" for status in item_statuses):
            order.status = "completed"

        elif all(status == "rejected" for status in item_statuses):
            order.status = "rejected"

        elif all(status == "cancelled" for status in item_statuses):
            order.status = "cancelled"

        elif all(status == "accepted" for status in item_statuses):
            order.status = "accepted"

        elif all(status != "pending" for status in item_statuses):
            order.status = "partially_processed"

        else:
            order.status = "pending"

        order.save(update_fields=["status"])

        return Response(
            {
                "message": "Order status updated successfully.",
                "order_item_id": order_item.id,
                "product": order_item.product.name,
                "item_status": order_item.status,
                "order_status": order.status,
            }
        )


class CustomerCancelOrderView(APIView):

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, pk):

        profile = request.user.profile

        if profile.role != "customer":
            raise PermissionDenied(
                "Only customers can cancel orders."
            )

        order = get_object_or_404(
            Order.objects.select_for_update(),
            pk=pk,
            buyer=profile,
        )

        if order_has_confirmed_payment(order):
            raise ValidationError(
                "This order has a confirmed payment and cannot be cancelled "
                "until a refund is processed."
            )
        if order_has_payment_in_progress(order):
            raise ValidationError(
                "This order has a payment in progress and cannot be cancelled "
                "or have its stock restored yet."
            )

        if order.status != "pending":
            raise ValidationError(
                "Only orders that are still pending can be cancelled."
            )

        order_items = list(
            order.items.select_for_update().select_related("product")
        )

        if not order_items:
            raise ValidationError(
                "This order has no items."
            )

        if any(item.status != "pending" for item in order_items):
            raise ValidationError(
                "This order cannot be cancelled because an item "
                "has already been processed."
            )

        for item in order_items:

            product = Product.objects.select_for_update().get(
                pk=item.product_id
            )

            product.quantity += _quantity_for_current_stock_unit(item, product)
            product.is_available = True

            product.save(
                update_fields=["quantity", "is_available"]
            )

            item.status = "cancelled"
            item.save(update_fields=["status"])

        order.status = "cancelled"
        order.save(update_fields=["status"])

        return Response(
            {
                "message": f"Order #{order.id} cancelled successfully.",
                "order_status": order.status,
            }
        )


class RazorpayPaymentInitiateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        profile = request.user.profile
        if profile.role != "customer":
            raise PermissionDenied("Only customers can pay for orders.")

        raw_key = request.headers.get("Idempotency-Key")
        try:
            idempotency_key = uuid.UUID(raw_key) if raw_key else None
        except (ValueError, TypeError, AttributeError):
            raise ValidationError(
                {"Idempotency-Key": "Provide a valid UUID idempotency key."}
            )
        if idempotency_key is None:
            raise ValidationError(
                {"Idempotency-Key": "This header is required."}
            )

        try:
            attempt, key_id = initiate_razorpay_payment(
                order_id=pk,
                buyer=profile,
                idempotency_key=idempotency_key,
            )
        except Order.DoesNotExist:
            return Response(
                {"detail": "Order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except PaymentInitiationInProgress as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_409_CONFLICT,
            )
        except PaymentReconciliationRequired as exc:
            return Response(
                {
                    "detail": str(exc),
                    "reconciliation_required": True,
                },
                status=status.HTTP_409_CONFLICT,
            )
        except PaymentNotEligible as exc:
            raise ValidationError({"payment": str(exc)})
        except ImproperlyConfigured:
            return Response(
                {"detail": "Razorpay test configuration is unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RazorpayProviderError as exc:
            response_status = (
                status.HTTP_503_SERVICE_UNAVAILABLE
                if exc.retryable
                else status.HTTP_502_BAD_GATEWAY
            )
            return Response(
                {"detail": str(exc)},
                status=response_status,
            )

        return Response(
            {
                "key_id": key_id,
                "razorpay_order_id": attempt.provider_order_id,
                "amount": attempt.amount_minor,
                "currency": attempt.currency,
                "order_id": attempt.order_id,
                "payment_attempt_id": attempt.pk,
            },
            status=status.HTTP_200_OK,
        )


class RazorpayPaymentVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        profile = request.user.profile
        if profile.role != "customer":
            raise PermissionDenied("Only customers can verify order payments.")

        order = get_object_or_404(Order, pk=pk, buyer=profile)
        serializer = RazorpayVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            attempt = verify_razorpay_payment(
                order_id=order.pk,
                buyer=profile,
                provider_order_id=serializer.validated_data["razorpay_order_id"],
                payment_id=serializer.validated_data["razorpay_payment_id"],
                signature=serializer.validated_data["razorpay_signature"],
            )
        except PaymentVerificationError as exc:
            raise ValidationError({"payment": str(exc)})
        except ImproperlyConfigured:
            return Response(
                {"detail": "Razorpay test configuration is unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except RazorpayProviderError as exc:
            response_status = (
                status.HTTP_503_SERVICE_UNAVAILABLE
                if exc.retryable
                else status.HTTP_502_BAD_GATEWAY
            )
            return Response(
                {"detail": str(exc)},
                status=response_status,
            )

        order.refresh_from_db(fields=["payment_status"])
        response_status = (
            status.HTTP_202_ACCEPTED
            if attempt.status
            in {
                "created",
                "pending",
                "authorized",
                "reconciliation_required",
            }
            else status.HTTP_200_OK
        )
        return Response(
            {
                "order_id": order.pk,
                "payment_status": order.payment_status,
                "attempt": PaymentAttemptStatusSerializer(attempt).data,
            },
            status=response_status,
        )


class OrderPaymentStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        profile = request.user.profile
        if profile.role != "customer":
            raise PermissionDenied("Only customers can view order payment status.")

        order = get_object_or_404(
            Order.objects.prefetch_related("payment_attempts"),
            pk=pk,
            buyer=profile,
        )
        attempts = order.payment_attempts.order_by("-created_at", "-pk")

        return Response(
            {
                "order_id": order.pk,
                "payment_method": order.payment_method,
                "payment_status": order.payment_status,
                "attempts": PaymentAttemptStatusSerializer(
                    attempts,
                    many=True,
                ).data,
            }
        )


class RazorpayWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            result = process_razorpay_webhook(
                raw_body=request.body,
                signature=request.headers.get("X-Razorpay-Signature", ""),
                provider_event_id=request.headers.get(
                    "X-Razorpay-Event-Id",
                    "",
                ),
            )
        except ImproperlyConfigured:
            return Response(
                {"detail": "Razorpay webhook configuration is unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except WebhookProcessingError as exc:
            return Response(
                {"detail": str(exc)},
                status=exc.status_code,
            )

        return Response({"status": result}, status=status.HTTP_200_OK)
