from django.contrib import admin

from .models import Supermarket, SupermarketPrice, SupermarketPriceFetchRun


@admin.register(Supermarket)
class SupermarketAdmin(admin.ModelAdmin):
    list_display = ("name", "website", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)


@admin.register(SupermarketPrice)
class SupermarketPriceAdmin(admin.ModelAdmin):
    list_display = (
        "product_name",
        "supermarket",
        "matched_product",
        "pack_size_display",
        "pack_price",
        "normalized_price_per_kg_display",
        "location_display",
        "source_type",
        "source_url_approved",
        "date_checked",
        "is_active",
    )
    list_filter = (
        "is_active",
        "source_type",
        "source_url_approved",
        "price_type",
        "state",
        "district",
        "date_checked",
    )
    search_fields = (
        "supermarket__name",
        "matched_product__name",
        "product_name",
        "brand",
        "variety",
    )
    date_hierarchy = "date_checked"
    list_select_related = ("supermarket", "matched_product")

    @admin.display(description="Pack size")
    def pack_size_display(self, obj):
        return f"{obj.pack_size} {obj.get_pack_unit_display()}"

    @admin.display(description="Price per kg")
    def normalized_price_per_kg_display(self, obj):
        price_per_kg = obj.normalized_price_per_kg
        return "N/A" if price_per_kg is None else price_per_kg

    @admin.display(description="Location")
    def location_display(self, obj):
        location = ", ".join(
            value for value in (obj.district, obj.state) if value
        )
        return location or "-"


@admin.register(SupermarketPriceFetchRun)
class SupermarketPriceFetchRunAdmin(admin.ModelAdmin):
    list_display = (
        "supermarket",
        "started_at",
        "completed_at",
        "status",
        "products_checked",
        "products_imported",
        "products_updated",
        "products_skipped",
    )
    list_filter = ("status", "supermarket")
    search_fields = ("supermarket__name", "error_summary")
    readonly_fields = ("started_at",)
    list_select_related = ("supermarket",)
