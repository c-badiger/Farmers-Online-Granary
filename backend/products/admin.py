from django.contrib import admin
from .models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'category',
        'seller',
        'price',
        'quantity',
        'unit',
        'is_available',
    )

    list_filter = ('category', 'is_available')
    search_fields = ('name', 'seller__user__username')