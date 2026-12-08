from rest_framework import serializers

from .models import Supermarket, SupermarketPrice
from .providers import PROVIDERS


def normalize_location_name(value):
    return value.strip().title()


class SupermarketSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supermarket
        fields = [
            "id",
            "name",
            "website",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SupermarketPriceSerializer(serializers.ModelSerializer):
    normalized_price_per_kg = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        read_only=True,
        allow_null=True,
    )
    freshness_status = serializers.CharField(read_only=True)

    class Meta:
        model = SupermarketPrice
        fields = [
            "id",
            "supermarket",
            "matched_product",
            "product_name",
            "variety",
            "brand",
            "pack_size",
            "pack_unit",
            "pack_price",
            "normalized_price_per_kg",
            "price_type",
            "state",
            "district",
            "pincode",
            "source_url",
            "source_url_approved",
            "source_type",
            "external_product_id",
            "gtin",
            "date_checked",
            "observed_at",
            "retrieved_at",
            "expires_at",
            "freshness_status",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "normalized_price_per_kg",
            "created_at",
            "updated_at",
        ]

    def validate_state(self, value):
        return normalize_location_name(value)

    def validate_district(self, value):
        return normalize_location_name(value)

    def validate(self, attrs):
        supermarket = attrs.get(
            "supermarket",
            getattr(self.instance, "supermarket", None),
        )
        is_active = attrs.get(
            "is_active",
            getattr(self.instance, "is_active", True),
        )
        if supermarket and supermarket.is_active is False and is_active:
            raise serializers.ValidationError(
                {
                    "supermarket": (
                        "Active price records require an active supermarket."
                    )
                }
            )
        return attrs


class SupermarketPriceFilterSerializer(serializers.Serializer):
    supermarket = serializers.IntegerField(min_value=1, required=False)
    product_name = serializers.CharField(required=False, allow_blank=False)
    state = serializers.CharField(required=False, allow_blank=False)
    district = serializers.CharField(required=False, allow_blank=False)
    price_type = serializers.ChoiceField(
        choices=SupermarketPrice.PriceType.choices,
        required=False,
    )
    is_active = serializers.BooleanField(required=False)


class PublicSupermarketPriceSerializer(serializers.ModelSerializer):
    retailer_name = serializers.CharField(
        source="supermarket.name",
        read_only=True,
    )
    source_url = serializers.SerializerMethodField()
    normalized_price_per_kg = serializers.DecimalField(
        max_digits=18,
        decimal_places=2,
        read_only=True,
        allow_null=True,
    )
    freshness_status = serializers.SerializerMethodField()

    class Meta:
        model = SupermarketPrice
        fields = [
            "id",
            "retailer_name",
            "product_name",
            "brand",
            "variety",
            "pack_size",
            "pack_unit",
            "pack_price",
            "normalized_price_per_kg",
            "price_type",
            "state",
            "district",
            "pincode",
            "source_type",
            "source_url",
            "date_checked",
            "observed_at",
            "retrieved_at",
            "expires_at",
            "freshness_status",
        ]

    def get_source_url(self, obj):
        if not obj.source_url_approved:
            return None
        return obj.source_url or None

    def get_freshness_status(self, obj):
        return obj.get_freshness_status(self.context["as_of"])


class PublicSupermarketPriceQuerySerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    state = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=False,
    )
    district = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=False,
    )
    pincode = serializers.RegexField(
        regex=r"^\d{6}$",
        required=False,
        error_messages={"invalid": "Enter a six-digit pincode."},
    )
    price_type = serializers.ChoiceField(
        choices=SupermarketPrice.PriceType.choices,
        required=False,
    )


class RetailPriceFetchSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(
        choices=[(slug, provider.name) for slug, provider in PROVIDERS.items()],
    )
    product_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=False,
    )
    pincode = serializers.RegexField(
        regex=r"^\d{6}$",
        required=False,
        error_messages={"invalid": "Enter a six-digit pincode."},
    )
