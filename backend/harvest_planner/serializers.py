
from rest_framework import serializers
from .models import HarvestPlan, HarvestBooking


class HarvestPlanSerializer(serializers.ModelSerializer):

    class Meta:
        model = HarvestPlan
        fields = [
            "id",
            "farmer",
            "crop_name",
            "expected_harvest_date",
            "expected_quantity",
            "price_per_unit",
            "unit",
            "status",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "farmer",
            "created_at",
            "updated_at",
        ]


class CustomerHarvestPlanSerializer(serializers.ModelSerializer):

    farmer_name = serializers.SerializerMethodField()
    farm_name = serializers.CharField(
        source="farmer.farm_name",
        read_only=True,
    )
    village = serializers.CharField(
        source="farmer.village",
        read_only=True,
    )
    taluk = serializers.CharField(
        source="farmer.taluk",
        read_only=True,
    )
    district = serializers.CharField(
        source="farmer.district",
        read_only=True,
    )
    farming_type = serializers.CharField(
        source="farmer.farming_type",
        read_only=True,
    )

    class Meta:
        model = HarvestPlan
        fields = [
            "id",
            "farmer_name",
            "farm_name",
            "village",
            "taluk",
            "district",
            "farming_type",
            "crop_name",
            "expected_harvest_date",
            "expected_quantity",
            "price_per_unit",
            "unit",
            "status",
        ]

    def get_farmer_name(self, obj):
        user = obj.farmer.user
        return user.first_name.strip() or user.username


class HarvestBookingSerializer(serializers.ModelSerializer):

    harvest_plan = serializers.PrimaryKeyRelatedField(
        queryset=HarvestPlan.objects.filter(
            status__in=["planned", "available"]
        )
    )

    crop_name = serializers.CharField(
        source="harvest_plan.crop_name",
        read_only=True,
    )

    expected_harvest_date = serializers.DateField(
        source="harvest_plan.expected_harvest_date",
        read_only=True,
    )

    farmer_name = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    class Meta:
        model = HarvestBooking
        fields = [
            "id",
            "harvest_plan",
            "crop_name",
            "expected_harvest_date",
            "farmer_name",
            "customer_name",
            "quantity",
            "unit_price",
            "total_amount",
            "status",
            "delivery_address",
            "delivery_status",
            "payment_status",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "unit_price",
            "total_amount",
            "status",
            "delivery_status",
            "payment_status",
            "created_at",
            "updated_at",
        ]

    def get_farmer_name(self, obj):
        user = obj.harvest_plan.farmer.user
        return user.first_name.strip() or user.username

    def get_customer_name(self, obj):
        user = obj.customer.user
        return user.first_name.strip() or user.username

    def get_payment_status(self, obj):
        payment = obj.payment_attempts.order_by(
            "-created_at"
        ).first()

        if payment is None:
            return "unpaid"

        return payment.status
