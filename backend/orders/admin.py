from django.contrib import admin
from .models import (
    Order,
    OrderItem,
    PaymentAttempt,
    PaymentRefund,
    PaymentWebhookEvent,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("created_at", "quantity_unit")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "buyer",
        "total_amount",
        "status",
        "created_at",
    )

    list_filter = ("status", "created_at")
    search_fields = ("buyer__user__username",)
    readonly_fields = ("payment_method", "payment_status")
    inlines = [OrderItemInline]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = (
        "order",
        "product",
        "seller",
        "quantity",
        "quantity_unit",
        "unit_price",
    )

    list_filter = ("created_at",)
    search_fields = (
        "product__name",
        "seller__user__username",
        "order__buyer__user__username",
    )


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order",
        "gateway",
        "status",
        "amount_minor",
        "currency",
        "created_at",
    )
    readonly_fields = tuple(field.name for field in PaymentAttempt._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentWebhookEvent)
class PaymentWebhookEventAdmin(admin.ModelAdmin):
    list_display = (
        "gateway",
        "provider_event_id",
        "event_type",
        "processing_status",
        "received_at",
    )
    readonly_fields = tuple(
        field.name for field in PaymentWebhookEvent._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentRefund)
class PaymentRefundAdmin(admin.ModelAdmin):
    list_display = (
        "provider_refund_id",
        "payment_attempt",
        "amount_minor",
        "currency",
        "status",
        "created_at",
    )
    readonly_fields = tuple(field.name for field in PaymentRefund._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
