
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from products.permissions import IsFarmer
from products.models import Product

from .models import HarvestPlan, HarvestBooking
from .serializers import (
    HarvestPlanSerializer,
    CustomerHarvestPlanSerializer,
    HarvestBookingSerializer,
)
from .permissions import IsCustomer


class HarvestPlanListCreateView(generics.ListCreateAPIView):
    serializer_class = HarvestPlanSerializer
    permission_classes = [IsFarmer]

    def get_queryset(self):
        return HarvestPlan.objects.filter(
            farmer=self.request.user.profile
        )

    def perform_create(self, serializer):
        serializer.save(
            farmer=self.request.user.profile
        )


class HarvestPlanDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = HarvestPlanSerializer
    permission_classes = [IsFarmer]

    def get_queryset(self):
        return HarvestPlan.objects.filter(
            farmer=self.request.user.profile
        )


class ProductDemandPredictionView(APIView):
    permission_classes = [IsFarmer]

    def get(self, request):
        profile = request.user.profile

        today = timezone.now()
        recent_start = today - timedelta(days=90)
        previous_start = today - timedelta(days=180)

        products = Product.objects.filter(
            seller=profile
        ).annotate(
            recent_quantity=Sum(
                "order_items__quantity",
                filter=Q(
                    order_items__status="completed",
                    order_items__created_at__gte=recent_start,
                    order_items__created_at__lt=today,
                ),
            ),
            previous_quantity=Sum(
                "order_items__quantity",
                filter=Q(
                    order_items__status="completed",
                    order_items__created_at__gte=previous_start,
                    order_items__created_at__lt=recent_start,
                ),
            ),
        ).order_by("name")

        predictions = []

        for product in products:
            recent = product.recent_quantity or 0
            previous = product.previous_quantity or 0

            if previous == 0:
                level = "insufficient_data"
                explanation = (
                    "Not enough previous sales history "
                    "to compare demand reliably."
                )
            else:
                change = ((recent - previous) / previous) * 100

                if change >= 20:
                    level = "high"
                    explanation = (
                        "Completed sales increased compared "
                        "with the previous 90-day period."
                    )
                elif change <= -20:
                    level = "low"
                    explanation = (
                        "Completed sales decreased compared "
                        "with the previous period."
                    )
                else:
                    level = "medium"
                    explanation = (
                        "Completed sales remained relatively "
                        "stable compared with the previous period."
                    )

            predictions.append({
                "product_id": product.id,
                "product_name": product.name,
                "category": product.category,
                "unit": product.unit,
                "recent_sales": str(recent),
                "previous_sales": str(previous),
                "demand_level": level,
                "explanation": explanation,
            })

        return Response({
            "period_days": 90,
            "comparison": "Current 90 days vs previous 90 days",
            "predictions": predictions,
        })


class CustomerHarvestPlanListView(generics.ListAPIView):
    serializer_class = CustomerHarvestPlanSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        return HarvestPlan.objects.filter(
            status__in=["planned", "available"]
        ).select_related(
            "farmer__user"
        ).order_by(
            "expected_harvest_date"
        )


# CUSTOMER: CREATE AND VIEW ADVANCE BOOKINGS

class CustomerHarvestBookingListCreateView(generics.ListCreateAPIView):
    serializer_class = HarvestBookingSerializer
    permission_classes = [IsCustomer]

    def get_queryset(self):
        return HarvestBooking.objects.filter(
            customer=self.request.user.profile
        ).select_related(
            "harvest_plan__farmer__user",
            "customer__user",
        )

    def perform_create(self, serializer):
        with transaction.atomic():

            delivery_address = serializer.validated_data.get(
                "delivery_address", ""
            ).strip()

            if not delivery_address:
                raise ValidationError({
                    "delivery_address": "Please provide a delivery address."
                })

            requested_plan = serializer.validated_data["harvest_plan"]

            plan = HarvestPlan.objects.select_for_update().get(
                pk=requested_plan.pk
            )

            if plan.status not in ["planned", "available"]:
                raise ValidationError(
                    "This harvest is not available for booking."
                )

            if plan.expected_harvest_date <= timezone.localdate():
                raise ValidationError(
                    "You can only book a future harvest."
                )

            if plan.price_per_unit is None or plan.price_per_unit <= 0:
                raise ValidationError(
                    "The farmer has not added a valid price for this harvest yet."
                )

            reserved_quantity = HarvestBooking.objects.filter(
                harvest_plan=plan,
                status__in=["pending", "accepted"],
            ).aggregate(
                total=Sum("quantity")
            )["total"] or Decimal("0")

            remaining_quantity = (
                plan.expected_quantity - reserved_quantity
            )

            requested_quantity = serializer.validated_data["quantity"]

            if requested_quantity > remaining_quantity:
                raise ValidationError({
                    "quantity": (
                        f"Only {remaining_quantity} "
                        f"{plan.unit} remaining for booking."
                    )
                })

            requested_total = (
                requested_quantity * plan.price_per_unit
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )

            serializer.save(
                harvest_plan=plan,
                customer=self.request.user.profile,
                unit_price=plan.price_per_unit,
                total_amount=requested_total,
            )


# FARMER: VIEW ALL BOOKINGS FOR THEIR HARVEST PLANS

class FarmerHarvestBookingListView(generics.ListAPIView):
    serializer_class = HarvestBookingSerializer
    permission_classes = [IsFarmer]

    def get_queryset(self):
        return HarvestBooking.objects.filter(
            harvest_plan__farmer=self.request.user.profile
        ).select_related(
            "harvest_plan__farmer__user",
            "customer__user",
        )


# FARMER: ACCEPT OR REJECT A BOOKING

class FarmerHarvestBookingStatusView(APIView):
    permission_classes = [IsFarmer]

    def patch(self, request, pk):
        new_status = request.data.get("status")

        if new_status not in ["accepted", "rejected"]:
            raise ValidationError(
                "Status must be either accepted or rejected."
            )

        with transaction.atomic():
            try:
                booking = HarvestBooking.objects.select_for_update().get(
                    pk=pk,
                    harvest_plan__farmer=request.user.profile,
                )
            except HarvestBooking.DoesNotExist:
                raise ValidationError(
                    "Booking not found."
                )

            if booking.status != "pending":
                raise ValidationError(
                    "Only pending bookings can be accepted or rejected."
                )

            booking.status = new_status
            booking.save(update_fields=["status", "updated_at"])

        return Response(
            HarvestBookingSerializer(booking).data
        )


# CUSTOMER: CANCEL THEIR OWN PENDING BOOKING

class CustomerHarvestBookingCancelView(APIView):
    permission_classes = [IsCustomer]

    def patch(self, request, pk):
        with transaction.atomic():
            try:
                booking = HarvestBooking.objects.select_for_update().get(
                    pk=pk,
                    customer=request.user.profile,
                )
            except HarvestBooking.DoesNotExist:
                raise ValidationError(
                    "Booking not found."
                )

            if booking.status != "pending":
                raise ValidationError(
                    "Only pending bookings can be cancelled."
                )

            booking.status = "cancelled"
            booking.save(update_fields=["status", "updated_at"])

        return Response(
            HarvestBookingSerializer(booking).data
        )


# FARMER: UPDATE DELIVERY STATUS OF A PAID ADVANCE BOOKING

class FarmerHarvestBookingDeliveryStatusView(APIView):
    permission_classes = [IsFarmer]

    ALLOWED_DELIVERY_STATUSES = [
        "processing",
        "ready_for_dispatch",
        "shipped",
        "out_for_delivery",
        "delivered",
    ]

    def patch(self, request, pk):
        new_status = request.data.get("delivery_status")

        if new_status not in self.ALLOWED_DELIVERY_STATUSES:
            raise ValidationError({
                "delivery_status": (
                    "Choose a valid delivery status: processing, "
                    "ready_for_dispatch, shipped, out_for_delivery, "
                    "or delivered."
                )
            })

        with transaction.atomic():
            try:
                booking = (
                    HarvestBooking.objects.select_for_update()
                    .get(
                        pk=pk,
                        harvest_plan__farmer=request.user.profile,
                    )
                )
            except HarvestBooking.DoesNotExist:
                raise ValidationError("Booking not found.")

            if booking.status != "accepted":
                raise ValidationError(
                    "Only accepted bookings can have delivery updates."
                )

            paid = booking.payment_attempts.filter(
                status="captured"
            ).exists()

            if not paid:
                raise ValidationError(
                    "Only successfully paid bookings can be processed."
                )

            if booking.delivery_status == "not_placed":
                raise ValidationError(
                    "The order has not been placed yet."
                )

            status_order = [
                "order_placed",
                "processing",
                "ready_for_dispatch",
                "shipped",
                "out_for_delivery",
                "delivered",
            ]

            current_position = status_order.index(
                booking.delivery_status
            )

            new_position = status_order.index(new_status)

            if new_position != current_position + 1:
                raise ValidationError(
                    "Please update the delivery status in sequence. "
                    "The next status is "
                    f"{status_order[current_position + 1]}."
                )

            booking.delivery_status = new_status
            booking.save(
                update_fields=["delivery_status", "updated_at"]
            )

        return Response(
            HarvestBookingSerializer(booking).data
        )
