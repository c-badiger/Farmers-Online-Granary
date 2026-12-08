from rest_framework import serializers
from .models import Order, OrderItem, PaymentAttempt


class OrderItemSerializer(serializers.ModelSerializer):

    product_name = serializers.CharField(
        source="product.name", read_only=True
    )

    seller_profile_id = serializers.IntegerField(
        source="seller_id",
        read_only=True,
    )
    farmer_name = serializers.SerializerMethodField()
    seller_name = serializers.SerializerMethodField()

    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "product_name",
            "seller",
            "seller_profile_id",
            "farmer_name",
            "seller_name",
            "quantity",
            "quantity_unit",
            "unit_price",
            "subtotal",
            "status",
        ]

        read_only_fields = [
            "seller",
            "quantity_unit",
            "unit_price",
            "subtotal",
            "status",
        ]

    def get_subtotal(self, obj):
        return obj.quantity * obj.unit_price

    def get_seller_name(self, obj):
        return self.get_farmer_name(obj)

    def get_farmer_name(self, obj):
        farmer = obj.seller
        full_name = " ".join(
            part.strip()
            for part in (farmer.user.first_name, farmer.user.last_name)
            if part and part.strip()
        )
        return full_name or farmer.farm_name or farmer.user.username


class OrderSerializer(serializers.ModelSerializer):

    items = serializers.SerializerMethodField()

    buyer_name = serializers.CharField(
        source="buyer.user.username", read_only=True
    )

    class Meta:
        model = Order
        fields = [
            "id",
            "buyer",
            "buyer_name",
            "items",
            "delivery_name",
            "delivery_mobile",
            "address_line",
            "village",
            "taluk",
            "district",
            "state",
            "pincode",
            "payment_method",
            "payment_status",
            "delivery_charge",
            "total_amount",
            "status",
            "created_at",
        ]

        read_only_fields = [
            "buyer",
            "payment_method",
            "total_amount",
            "payment_status",
            "status",
            "created_at",
        ]

    def get_items(self, obj):

        request = self.context.get("request")

        if request and request.user.is_authenticated:
            profile = getattr(request.user, "profile", None)

            if profile and profile.role == "farmer":
                items = obj.items.filter(seller=profile)

                return OrderItemSerializer(items, many=True).data

        return OrderItemSerializer(obj.items.all(), many=True).data


class PaymentAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentAttempt
        fields = [
            "id",
            "order",
            "gateway",
            "provider_order_id",
            "provider_payment_id",
            "amount_minor",
            "amount_refunded_minor",
            "currency",
            "status",
            "idempotency_key",
            "reconciliation_state",
            "reconciliation_checked_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PaymentAttemptStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentAttempt
        fields = [
            "id",
            "gateway",
            "provider_order_id",
            "provider_payment_id",
            "amount_minor",
            "amount_refunded_minor",
            "currency",
            "status",
            "reconciliation_state",
            "reconciliation_checked_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class RazorpayVerificationSerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField(max_length=100)
    razorpay_payment_id = serializers.CharField(max_length=100)
    razorpay_signature = serializers.RegexField(
        regex=r"^[a-fA-F0-9]{64}$",
        max_length=64,
    )