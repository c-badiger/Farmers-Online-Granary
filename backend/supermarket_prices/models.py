from decimal import Decimal, ROUND_HALF_UP
from datetime import date, datetime, timedelta

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Supermarket(models.Model):
    name = models.CharField(max_length=100, unique=True)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class SupermarketPrice(models.Model):
    class SourceType(models.TextChoices):
        MANUAL = "manual", "Manual"
        AUTOMATIC = "automatic", "Automatic"

    class PackUnit(models.TextChoices):
        KG = "kg", "Kilogram (kg)"
        G = "g", "Gram (g)"
        QUINTAL = "quintal", "Quintal"
        PIECE = "piece", "Piece"

    class PriceType(models.TextChoices):
        ONLINE = "online", "Online"
        PHYSICAL_STORE = "physical_store", "Physical store"

    class FreshnessStatus(models.TextChoices):
        CURRENT = "current", "Current"
        STALE = "stale", "Stale"
        EXPIRED = "expired", "Expired"

    CURRENT_MAX_AGE = timedelta(hours=24)
    STALE_MAX_AGE = timedelta(days=7)

    supermarket = models.ForeignKey(
        Supermarket,
        on_delete=models.PROTECT,
        related_name="prices",
    )
    matched_product = models.ForeignKey(
        "products.Product",
        on_delete=models.SET_NULL,
        related_name="supermarket_prices",
        null=True,
        blank=True,
    )
    product_name = models.CharField(max_length=150)
    variety = models.CharField(max_length=150, blank=True)
    brand = models.CharField(max_length=150, blank=True)
    pack_size = models.DecimalField(
        max_digits=10,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    pack_unit = models.CharField(max_length=10, choices=PackUnit.choices)
    pack_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    price_type = models.CharField(max_length=20, choices=PriceType.choices)
    state = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    source_url = models.URLField(blank=True)
    source_url_approved = models.BooleanField(default=False)
    source_type = models.CharField(
        max_length=10,
        choices=SourceType.choices,
        default=SourceType.MANUAL,
    )
    external_product_id = models.CharField(max_length=150, blank=True)
    gtin = models.CharField(max_length=14, blank=True)
    date_checked = models.DateField()
    observed_at = models.DateTimeField(null=True, blank=True)
    retrieved_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date_checked", "-created_at"]
        indexes = [
            models.Index(fields=["product_name"], name="smp_price_product_idx"),
            models.Index(fields=["state"], name="smp_price_state_idx"),
            models.Index(fields=["district"], name="smp_price_district_idx"),
            models.Index(fields=["date_checked"], name="smp_price_date_idx"),
            models.Index(fields=["is_active"], name="smp_price_active_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(pack_size__gt=0),
                name="smp_price_pack_size_gt0",
            ),
            models.CheckConstraint(
                condition=Q(pack_price__gt=0),
                name="smp_price_pack_price_gt0",
            ),
        ]

    @property
    def normalized_price_per_kg(self):
        if self.pack_unit == self.PackUnit.PIECE:
            return None

        kilograms_per_unit = {
            self.PackUnit.KG: Decimal("1"),
            self.PackUnit.G: Decimal("0.001"),
            self.PackUnit.QUINTAL: Decimal("100"),
        }.get(self.pack_unit)
        if kilograms_per_unit is None:
            return None

        pack_weight_kg = self.pack_size * kilograms_per_unit
        return (self.pack_price / pack_weight_kg).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )

    @property
    def freshness_status(self):
        return self.get_freshness_status()

    def get_freshness_status(self, as_of=None):
        as_of = as_of or timezone.now()
        if isinstance(as_of, date) and not isinstance(as_of, datetime):
            as_of = timezone.make_aware(
                datetime.combine(as_of, datetime.min.time())
            )
        if isinstance(as_of, datetime):
            as_of_date = (
                timezone.localtime(as_of).date()
                if timezone.is_aware(as_of)
                else as_of.date()
            )
        else:
            as_of_date = as_of

        if self.expires_at and self.expires_at < as_of_date:
            return self.FreshnessStatus.EXPIRED

        if self.observed_at:
            observed_at = self.observed_at
            if timezone.is_naive(observed_at) and timezone.is_aware(as_of):
                observed_at = timezone.make_aware(observed_at)
            elif timezone.is_aware(observed_at) and timezone.is_naive(as_of):
                as_of = timezone.make_aware(as_of)

            age = as_of - observed_at
            if age < timedelta(0):
                return self.FreshnessStatus.STALE
            if age <= self.CURRENT_MAX_AGE:
                return self.FreshnessStatus.CURRENT
            if age <= self.STALE_MAX_AGE:
                return self.FreshnessStatus.STALE
            return self.FreshnessStatus.EXPIRED

        if not self.date_checked:
            return self.FreshnessStatus.EXPIRED

        age_in_days = (as_of_date - self.date_checked).days
        if age_in_days < 0:
            return self.FreshnessStatus.STALE
        if age_in_days == 0:
            return self.FreshnessStatus.CURRENT
        if age_in_days <= self.STALE_MAX_AGE.days:
            return self.FreshnessStatus.STALE
        return self.FreshnessStatus.EXPIRED

    def __str__(self):
        return (
            f"{self.product_name} at {self.supermarket} "
            f"({self.date_checked})"
        )


class SupermarketPriceFetchRun(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        SUCCESS = "success", "Success"
        PARTIAL_SUCCESS = "partial_success", "Partial success"
        FAILED = "failed", "Failed"

    supermarket = models.ForeignKey(
        Supermarket,
        on_delete=models.PROTECT,
        related_name="price_fetch_runs",
    )
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    products_checked = models.PositiveIntegerField(default=0)
    products_imported = models.PositiveIntegerField(default=0)
    products_updated = models.PositiveIntegerField(default=0)
    products_skipped = models.PositiveIntegerField(default=0)
    error_summary = models.CharField(max_length=500, blank=True)
    source_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.supermarket} price fetch ({self.started_at})"
