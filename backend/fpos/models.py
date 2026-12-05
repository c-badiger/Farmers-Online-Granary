from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

from accounts.models import UserProfile
from .storage import PrivateFPORegistrationStorage
from .validators import validate_registration_document


mobile_validator = RegexValidator(
    regex=r"^\+?[0-9\s()-]{7,20}$",
    message="Enter a valid contact mobile number.",
)


class FPO(models.Model):
    class LegalOrganisationType(models.TextChoices):
        PRODUCER_COMPANY = "producer_company", "Producer company"
        COOPERATIVE_SOCIETY = "cooperative_society", "Cooperative society"
        SOCIETY = "society", "Society"
        TRUST = "trust", "Trust"
        SECTION_8_COMPANY = "section_8_company", "Section 8 company"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    name = models.CharField(max_length=200)
    description = models.TextField()
    legal_organisation_type = models.CharField(
        max_length=30,
        choices=LegalOrganisationType.choices,
    )
    registration_number = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100)
    taluk = models.CharField(max_length=100)
    village = models.CharField(max_length=100)
    main_crops = models.JSONField(default=list)
    contact_mobile = models.CharField(
        max_length=20,
        validators=[mobile_validator],
    )
    contact_email = models.EmailField(blank=True)
    authorised_person_name = models.CharField(max_length=150)
    authorised_person_mobile = models.CharField(
        max_length=20,
        validators=[mobile_validator],
    )
    registration_document = models.FileField(
        upload_to="registrations/",
        storage=PrivateFPORegistrationStorage(),
        validators=[validate_registration_document],
    )
    submitted_by = models.ForeignKey(
        UserProfile,
        on_delete=models.PROTECT,
        related_name="submitted_fpos",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    admin_review_remarks = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_fpo_registrations",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def clean(self):
        super().clean()
        if self.submitted_by_id and self.submitted_by.role != "farmer":
            raise ValidationError(
                {"submitted_by": "FPO registrations must be submitted by a farmer."}
            )
        if self.status != self.Status.PENDING:
            if not self.reviewed_by_id or not self.reviewed_at:
                raise ValidationError(
                    "Reviewed FPO registrations must record a reviewer and review time."
                )
            if not self.reviewed_by.is_staff:
                raise ValidationError(
                    {"reviewed_by": "Only staff users can review FPO registrations."}
                )

    def __str__(self):
        return f"{self.name} ({self.get_status_display()})"


class FPOJoinRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    fpo = models.ForeignKey(
        FPO,
        on_delete=models.CASCADE,
        related_name="join_requests",
    )
    farmer = models.ForeignKey(
        UserProfile,
        on_delete=models.CASCADE,
        related_name="fpo_join_requests",
    )
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_fpo_join_requests",
    )
    review_remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["fpo", "farmer"],
                condition=Q(status="pending"),
                name="unique_pending_fpo_join_request",
            ),
        ]

    def clean(self):
        super().clean()
        if self.farmer_id and self.farmer.role != "farmer":
            raise ValidationError(
                {"farmer": "Only farmers can request to join an FPO."}
            )
        if self.fpo_id and self.fpo.submitted_by_id == self.farmer_id:
            raise ValidationError("Farmers cannot request to join their own FPO.")
        if (
            self.fpo_id
            and self.status == self.Status.PENDING
            and self.fpo.status != FPO.Status.APPROVED
        ):
            raise ValidationError(
                {"fpo": "Join requests can only be made to approved FPOs."}
            )
        if self.reviewed_by_id and not (
            self.reviewed_by.is_staff
            or (
                self.fpo_id
                and self.fpo.submitted_by.user_id == self.reviewed_by_id
            )
        ):
            raise ValidationError(
                {"reviewed_by": "The reviewer must be an FPO authorised account or staff."}
            )

    def __str__(self):
        return f"{self.farmer.user.username} -> {self.fpo.name} ({self.status})"
