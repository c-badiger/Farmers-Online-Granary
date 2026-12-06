
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

from .validators import (
    validate_profile_picture,
    validate_verification_document,
)
from .storage import PrivateVerificationStorage


class UserProfile(models.Model):

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        MORE_INFO_REQUIRED = "more_info_required", "More information required"
        SUSPENDED = "suspended", "Suspended"

    ROLE_CHOICES = [
        ("farmer", "Farmer"),
        ("customer", "Customer"),
    ]

    FARMING_TYPE_CHOICES = [
        ("organic", "Organic"),
        ("conventional", "Conventional"),
        ("mixed", "Mixed"),
        ("other", "Other"),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile"
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES)

    mobile = models.CharField(max_length=15, unique=True)
    profile_picture = models.ImageField(
        upload_to="profile_pictures/",
        blank=True,
        null=True,
        validators=[validate_profile_picture],
    )

    village = models.CharField(max_length=100, blank=True)
    taluk = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)

    farm_name = models.CharField(max_length=150, blank=True)

    farming_type = models.CharField(
        max_length=20,
        choices=FARMING_TYPE_CHOICES,
        blank=True
    )

    crops_grown = models.TextField(blank=True)

    farm_size = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Farm size in acres"
    )

    is_verified_farmer = models.BooleanField(default=False)
    verification_status = models.CharField(
        max_length=32,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
        db_index=True,
    )
    is_public_profile = models.BooleanField(default=False)

    preferred_language = models.CharField(
        max_length=20,
        default="Kannada"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"


class FarmerVerificationDocument(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        REVIEWED = "reviewed", "Reviewed"

    farmer = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="verification_documents",
    )
    file = models.FileField(
        storage=PrivateVerificationStorage(),
        upload_to="farmers/%Y/%m/",
        validators=[validate_verification_document],
    )
    original_filename = models.CharField(max_length=255)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_farmer_documents",
    )

    class Meta:
        ordering = ["-uploaded_at", "-pk"]

    def __str__(self):
        return f"Verification document for profile #{self.farmer_id}"


class FarmerVerificationAudit(models.Model):
    farmer = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="verification_history",
    )
    actor = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="farmer_verification_actions",
    )
    previous_status = models.CharField(
        max_length=32,
        choices=UserProfile.VerificationStatus.choices,
    )
    new_status = models.CharField(
        max_length=32,
        choices=UserProfile.VerificationStatus.choices,
    )
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return (
            f"Profile #{self.farmer_id}: {self.previous_status} "
            f"to {self.new_status}"
        )
