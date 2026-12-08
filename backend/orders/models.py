import uuid

from django.db import models
from django.db.models import Q
from accounts.models import UserProfile
from products.models import Product


class Order(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("cod", "Cash on Delivery"),
        ("upi", "UPI"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("partially_refunded", "Partially Refunded"),
        ("refunded", "Refunded"),
    ]

    buyer = models.ForeignKey(
        UserProfile, on_delete=models.CASCADE, related_name="orders"
    )

    # Delivery details stored as a snapshot for each order
    delivery_name = models.CharField(max_length=150, blank=True)
    delivery_mobile = models.CharField(max_length=15, blank=True)
    address_line = models.CharField(max_length=255, blank=True)
    village = models.CharField(max_length=100, blank=True)
    taluk = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, default="Karnataka", blank=True)
    pincode = models.CharField(max_length=10, blank=True)

    # Payment information
    payment_method = models.CharField(
        max_length=10,
        choices=PAYMENT_METHOD_CHOICES,
        default="cod",
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="pending",
    )

    delivery_charge = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )

    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    checkout_idempotency_key = models.UUIDField(null=True, blank=True)
    checkout_request_hash = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["buyer", "checkout_idempotency_key"],
                name="unique_order_checkout_key_per_buyer",
            ),
        ]

    def __str__(self):
        return f"Order #{self.id} - {self.buyer.user.username}"


class PaymentAttempt(models.Model):
    class Gateway(models.TextChoices):
        RAZORPAY = "razorpay", "Razorpay"

    class Status(models.TextChoices):
        CREATED = "created", "Created"
        PENDING = "pending", "Pending"
        AUTHORIZED = "authorized", "Authorized"
        CAPTURED = "captured", "Captured"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially Refunded"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"
        RECONCILIATION_REQUIRED = (
            "reconciliation_required",
            "Reconciliation Required",
        )

    class ReconciliationState(models.TextChoices):
        NOT_REQUIRED = "not_required", "Not Required"
        REQUIRED = "required", "Required"
        NO_MATCH = "no_match", "No Provider Order Found"
        MATCHED = "matched", "Provider Order Matched"
        AMBIGUOUS = "ambiguous", "Ambiguous Provider Result"
        CONFIRMED_ABSENT = "confirmed_absent", "Confirmed Absent"

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="payment_attempts",
    )
    gateway = models.CharField(
        max_length=20,
        choices=Gateway.choices,
        default=Gateway.RAZORPAY,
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
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.CREATED,
    )
    amount_refunded_minor = models.PositiveBigIntegerField(default=0)
    reconciliation_state = models.CharField(
        max_length=20,
        choices=ReconciliationState.choices,
        default=ReconciliationState.NOT_REQUIRED,
    )
    reconciliation_checked_at = models.DateTimeField(null=True, blank=True)
    reconciliation_note = models.CharField(max_length=255, blank=True)
    idempotency_key = models.UUIDField(default=uuid.uuid4)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "idempotency_key"],
                name="unique_payment_attempt_key_per_order",
            ),
            models.UniqueConstraint(
                fields=["order"],
                condition=Q(
                    status__in=[
                        "created",
                        "pending",
                        "authorized",
                        "reconciliation_required",
                    ]
                ),
                name="unique_active_payment_attempt_per_order",
            ),
            models.CheckConstraint(
                condition=Q(amount_minor__gt=0),
                name="payment_attempt_amount_positive",
            ),
            models.CheckConstraint(
                condition=Q(amount_refunded_minor__lte=models.F("amount_minor")),
                name="payment_attempt_refund_not_over_amount",
            ),
        ]

    def __str__(self):
        return f"{self.gateway} payment for Order #{self.order_id}"


class PaymentRefund(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    payment_attempt = models.ForeignKey(
        PaymentAttempt,
        on_delete=models.CASCADE,
        related_name="refunds",
    )
    provider_refund_id = models.CharField(max_length=100, unique=True)
    amount_minor = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="INR")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(amount_minor__gt=0),
                name="payment_refund_amount_positive",
            ),
        ]

    def __str__(self):
        return f"Refund {self.provider_refund_id} for attempt #{self.payment_attempt_id}"


class PaymentWebhookEvent(models.Model):
    class Gateway(models.TextChoices):
        RAZORPAY = "razorpay", "Razorpay"

    class ProcessingStatus(models.TextChoices):
        RECEIVED = "received", "Received"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    gateway = models.CharField(
        max_length=20,
        choices=Gateway.choices,
        default=Gateway.RAZORPAY,
    )
    provider_event_id = models.CharField(max_length=128)
    event_type = models.CharField(max_length=100)
    payload_sha256 = models.CharField(max_length=64)
    processing_status = models.CharField(
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.RECEIVED,
    )
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["gateway", "provider_event_id"],
                name="unique_payment_webhook_event_per_gateway",
            ),
        ]

    def __str__(self):
        return f"{self.gateway} event {self.provider_event_id}"


class OrderItem(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
        ("completed", "Completed"),
    ]

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items",
    )

    seller = models.ForeignKey(
        UserProfile,
        on_delete=models.PROTECT,
        related_name="sold_order_items",
    )

    quantity = models.DecimalField(
        max_digits=11,
        decimal_places=3,
    )

    quantity_unit = models.CharField(max_length=20, null=True, blank=True)

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} - Order #{self.order.id}"
