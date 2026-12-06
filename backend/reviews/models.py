from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from accounts.models import UserProfile
from orders.models import Order


class FarmerReview(models.Model):
    customer = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="farmer_reviews_written",
    )
    farmer = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="farmer_reviews_received",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="farmer_reviews",
    )
    overall_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    quality_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    freshness_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    packaging_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    communication_rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.CharField(max_length=1000, blank=True)
    is_visible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "farmer"],
                name="uniq_farmer_review_order",
            ),
            *[
                models.CheckConstraint(
                    condition=models.Q(**{f"{field}__gte": 1})
                    & models.Q(**{f"{field}__lte": 5}),
                    name=f"fr_{field}_1_5",
                )
                for field in (
                    "overall_rating",
                    "quality_rating",
                    "freshness_rating",
                    "packaging_rating",
                    "communication_rating",
                )
            ],
        ]

    def __str__(self):
        return f"Review of farmer #{self.farmer_id} for order #{self.order_id}"


class ReviewReport(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    review = models.ForeignKey(
        FarmerReview,
        on_delete=models.CASCADE,
        related_name="reports",
    )
    reporter = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="farmer_review_reports",
    )
    reason = models.CharField(max_length=1000)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["review", "reporter"],
                name="uniq_review_reporter",
            ),
        ]

    def __str__(self):
        return f"Report #{self.pk} on farmer review #{self.review_id}"


class ReviewModerationAudit(models.Model):
    review = models.ForeignKey(
        FarmerReview,
        on_delete=models.CASCADE,
        related_name="moderation_history",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="farmer_review_moderation_actions",
    )
    previous_visibility = models.BooleanField()
    new_visibility = models.BooleanField()
    reason = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"Moderation for farmer review #{self.review_id}"
