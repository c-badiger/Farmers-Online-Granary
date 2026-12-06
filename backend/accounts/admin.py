from django.contrib import admin
from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "role",
        "mobile",
        "district",
        "farming_type",
        "verification_status",
    )

    list_filter = (
        "role",
        "district",
        "farming_type",
        "verification_status",
    )

    search_fields = (
        "user__username",
        "mobile",
        "district",
        "village",
        "farm_name",
        "crops_grown",
    )

    readonly_fields = ("is_verified_farmer", "verification_status")

    fieldsets = (
        ("Account Information", {"fields": ("user", "role", "mobile")}),
        ("Location", {"fields": ("village", "taluk", "district")}),
        (
            "Farm Details",
            {
                "fields": (
                    "farm_name",
                    "farming_type",
                    "crops_grown",
                    "farm_size",
                )
            },
        ),
        (
            "Verification",
            {"fields": ("verification_status", "is_verified_farmer")},
        ),
        ("Preferences", {"fields": ("preferred_language",)}),
    )
