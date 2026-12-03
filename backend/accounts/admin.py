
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
        "is_verified_farmer",
    )

    list_filter = (
        "role",
        "district",
        "farming_type",
        "is_verified_farmer",
    )

    search_fields = (
        "user__username",
        "mobile",
        "district",
        "village",
        "farm_name",
        "crops_grown",
    )

    list_editable = ("is_verified_farmer",)

    fieldsets = (
        ("Account Information", {
            "fields": ("user", "role", "mobile")
        }),
        ("Location", {
            "fields": ("village", "taluk", "district")
        }),
        ("Farm Details", {
            "fields": (
                "farm_name",
                "farming_type",
                "crops_grown",
                "farm_size",
            )
        }),
        ("Verification", {
            "fields": ("is_verified_farmer",)
        }),
        ("Preferences", {
            "fields": ("preferred_language",)
        }),
    )
