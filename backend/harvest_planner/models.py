
from django.db import models
from django.core.validators import MinValueValidator
from accounts.models import UserProfile


class HarvestPlan(models.Model):

    STATUS_CHOICES = [
        ("planned", "Planned"),
        ("available", "Available"),
        ("harvested", "Harvested"),
        ("cancelled", "Cancelled"),
    ]

    UNIT_CHOICES = [
        ("kg", "Kilogram"),
        ("quintal", "Quintal"),
        ("ton", "Tonne"),
    ]

    farmer = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="harvest_plans",
    )

    crop_name = models.CharField(max_length=150)

    expected_harvest_date = models.DateField()

    expected_quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )

    # Farmer's selling price for one selected unit
    price_per_unit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)],
    )

    unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default="kg",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="planned",
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["expected_harvest_date", "-created_at"]

    def __str__(self):
        return f"{self.crop_name} - {self.expected_harvest_date}"


class HarvestBooking(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]

    DELIVERY_STATUS_CHOICES = [
        ("not_placed", "Not Placed"),
        ("order_placed", "Order Placed"),
        ("processing", "Processing"),
        ("ready_for_dispatch", "Ready for Dispatch"),
        ("shipped", "Shipped"),
        ("out_for_delivery", "Out for Delivery"),
        ("delivered", "Delivered"),
    ]

    harvest_plan = models.ForeignKey(
        HarvestPlan,
        on_delete=models.PROTECT,
        related_name="bookings",
    )

    customer = models.ForeignKey(
        UserProfile,
        on_delete=models.PROTECT,
        related_name="harvest_bookings",
    )

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )

    # Price snapshot: preserves agreed price if plan changes later
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
    )

    # Total booking amount in INR
    total_amount = models.DecimalField(
        max_digits=22,
        decimal_places=2,
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    # Customer's delivery address for this particular booking
    delivery_address = models.TextField(
        blank=True,
        default="",
    )

    # Updated to order_placed only after successful payment
    delivery_status = models.CharField(
        max_length=30,
        choices=DELIVERY_STATUS_CHOICES,
        default="not_placed",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="harvest_booking_quantity_positive",
            ),
        ]

    def __str__(self):
        return f"Booking #{self.id} - {self.harvest_plan.crop_name}"


class HarvestBookingPaymentAttempt(models.Model):
    """
    Separate Razorpay payment record for a HarvestBooking.

    This model is intentionally independent of the existing
    orders.PaymentAttempt model.
    """

    class Gateway(models.TextChoices):
        RAZORPAY = "razorpay", "Razorpay"

    class Status(models.TextChoices):
        CREATED = "created", "Created"
        PENDING = "pending", "Pending"
        AUTHORIZED = "authorized", "Authorized"
        CAPTURED = "captured", "Captured"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially Refunded"
        REFUNDED = "refunded", "Refunded"
        FAILED = "failed", "Failed"
        RECONCILIATION_REQUIRED = (
            "reconciliation_required",
            "Reconciliation Required",
        )

    booking = models.ForeignKey(
        HarvestBooking,
        on_delete=models.PROTECT,
        related_name="payment_attempts",
    )

    gateway = models.CharField(
        max_length=20,
        choices=Gateway.choices,
        default=Gateway.RAZORPAY,
    )

    # Amount is stored in paise, not rupees
    amount_minor = models.PositiveBigIntegerField(
        validators=[MinValueValidator(1)],
    )

    currency = models.CharField(
        max_length=3,
        default="INR",
    )

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.CREATED,
    )

    # Prevents duplicate payment initiation on retries
    idempotency_key = models.CharField(
        max_length=100,
        unique=True,
    )

    provider_order_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )

    provider_payment_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )

    amount_refunded_minor = models.PositiveBigIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_minor__gt=0),
                name="harvest_payment_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    amount_refunded_minor__lte=models.F("amount_minor")
                ),
                name="harvest_payment_refund_not_over_amount",
            ),
            models.UniqueConstraint(
                fields=["booking"],
                condition=models.Q(
                    status__in=[
                        "created",
                        "pending",
                        "authorized",
                        "reconciliation_required",
                    ]
                ),
                name="one_active_harvest_payment_attempt",
            ),
        ]

    def __str__(self):
        return (
            f"Harvest Booking Payment #{self.id} "
            f"- Booking #{self.booking_id}"
        )
