
from django.db import models
from django.contrib.auth.models import User
from .validators import validate_profile_picture


class UserProfile(models.Model):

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
    is_public_profile = models.BooleanField(default=False)

    preferred_language = models.CharField(
        max_length=20,
        default="Kannada"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"
