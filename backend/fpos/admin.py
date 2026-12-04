from django.contrib import admin

from .models import FPO, FPOJoinRequest


@admin.register(FPO)
class FPOAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "legal_organisation_type",
        "district",
        "taluk",
        "status",
        "submitted_by",
        "created_at",
        "reviewed_at",
    )
    list_filter = (
        "status",
        "legal_organisation_type",
        "district",
        "created_at",
    )
    search_fields = (
        "name",
        "registration_number",
        "district",
        "taluk",
        "submitted_by__user__username",
        "authorised_person_name",
    )
    readonly_fields = (
        "submitted_by",
        "status",
        "admin_review_remarks",
        "reviewed_by",
        "reviewed_at",
        "created_at",
        "updated_at",
        "registration_document_name",
    )
    exclude = ("registration_document",)

    @admin.display(description="Registration document")
    def registration_document_name(self, obj):
        return obj.registration_document.name if obj.registration_document else ""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FPOJoinRequest)
class FPOJoinRequestAdmin(admin.ModelAdmin):
    list_display = (
        "fpo",
        "farmer",
        "status",
        "reviewed_by",
        "created_at",
        "updated_at",
    )
    list_filter = ("status", "fpo", "created_at")
    search_fields = (
        "fpo__name",
        "farmer__user__username",
        "farmer__user__first_name",
        "farmer__mobile",
    )
    readonly_fields = (
        "fpo",
        "farmer",
        "status",
        "review_remarks",
        "reviewed_by",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
