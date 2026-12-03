from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import UserProfile
from .validators import validate_quality_image


class Product(models.Model):

    CATEGORY_CHOICES = [
        ("pulses", "Pulses"),
        ("millets", "Millets"),
        ("cereals", "Cereals"),
    ]

    UNIT_CHOICES = [
        ("kg", "Kilogram"),
        ("quintal", "Quintal"),
        ("ton", "Tonne"),
        ("piece", "Piece"),
    ]

    seller = models.ForeignKey(
        UserProfile, on_delete=models.CASCADE, related_name="products"
    )

    name = models.CharField(max_length=150)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES)
    description = models.TextField(blank=True)

    price = models.DecimalField(max_digits=10, decimal_places=2)

    quantity = models.DecimalField(max_digits=10, decimal_places=2)

    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default="kg")

    image = models.ImageField(upload_to="products/", blank=True, null=True)

    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class QualityReport(models.Model):
    class Grade(models.TextChoices):
        A = "A", "A"
        B = "B", "B"
        C = "C", "C"

    class CleaningStatus(models.TextChoices):
        CLEANED = "cleaned", "Cleaned"
        NOT_CLEANED = "not_cleaned", "Not cleaned"
        NOT_SPECIFIED = "not_specified", "Not specified"

    class Status(models.TextChoices):
        PENDING_REVIEW = "pending_review", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REINSPECTION_REQUESTED = "reinspection_requested", "Reinspection requested"

    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quality_reports",
    )
    product_name = models.CharField(max_length=150)
    farmer = models.ForeignKey(
        UserProfile,
        on_delete=models.SET_NULL,
        null=True,
        related_name="quality_reports",
    )
    farmer_grade = models.CharField(max_length=1, choices=Grade.choices)
    harvest_date = models.DateField()
    variety = models.CharField(max_length=150)
    storage_method = models.CharField(max_length=150)
    cleaning_status = models.CharField(
        max_length=20,
        choices=CleaningStatus.choices,
        default=CleaningStatus.NOT_SPECIFIED,
    )
    packaging_information = models.TextField()
    moisture_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    description = models.TextField(blank=True)
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING_REVIEW,
    )

    # These fields store provisional engine output only; they never assign a grade
    # or approve a report.
    ai_result = models.JSONField(default=dict, blank=True)
    ai_confidence = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    ai_engine = models.CharField(max_length=128, blank=True)
    ai_assessed_at = models.DateTimeField(null=True, blank=True)
    ai_manual_review_required = models.BooleanField(default=True)

    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at", "-pk"]

    def clean(self):
        super().clean()
        errors = {}

        if self.farmer and self.farmer.role != "farmer":
            errors["farmer"] = "Quality reports must be submitted by a farmer."

        if (
            self.product_id
            and self.farmer_id
            and self.product.seller_id != self.farmer_id
        ):
            errors["product"] = "The selected product must belong to this farmer."

        if errors:
            raise ValidationError(errors)

    @property
    def is_verified(self):
        return self.status == self.Status.APPROVED

    def __str__(self):
        return f"{self.product_name} quality report #{self.pk or 'new'}"


class QualityReportImage(models.Model):
    report = models.ForeignKey(
        QualityReport,
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(
        upload_to="quality_reports/",
        validators=[validate_quality_image],
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at", "pk"]

    def __str__(self):
        return f"Image for quality report #{self.report_id}"


class QualityReview(models.Model):
    class Action(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        REINSPECTION_REQUESTED = "reinspection_requested", "Reinspection requested"

    report = models.ForeignKey(
        QualityReport,
        on_delete=models.PROTECT,
        related_name="review_history",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="quality_reviews",
    )
    action = models.CharField(max_length=30, choices=Action.choices)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]

    def clean(self):
        super().clean()
        if self.reviewer_id and not self.reviewer.is_staff:
            raise ValidationError(
                {"reviewer": "Only Django staff users can review quality reports."}
            )

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError("Quality review history entries are immutable.")
        self.full_clean()
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Quality review history entries cannot be deleted.")

    def __str__(self):
        return f"{self.action} review for quality report #{self.report_id}"
