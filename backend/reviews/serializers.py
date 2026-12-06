from rest_framework import serializers

from accounts.models import UserProfile
from orders.models import Order

from .models import FarmerReview, ReviewModerationAudit, ReviewReport


class FarmerReviewCreateSerializer(serializers.ModelSerializer):
    order = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all())
    farmer = serializers.PrimaryKeyRelatedField(
        queryset=UserProfile.objects.filter(role="farmer"),
    )

    class Meta:
        model = FarmerReview
        fields = [
            "id",
            "order",
            "farmer",
            "overall_rating",
            "quality_rating",
            "freshness_rating",
            "packaging_rating",
            "communication_rating",
            "comment",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
        extra_kwargs = {
            "overall_rating": {"min_value": 1, "max_value": 5},
            "quality_rating": {
                "required": False,
                "allow_null": True,
                "min_value": 1,
                "max_value": 5,
            },
            "freshness_rating": {
                "required": False,
                "allow_null": True,
                "min_value": 1,
                "max_value": 5,
            },
            "packaging_rating": {
                "required": False,
                "allow_null": True,
                "min_value": 1,
                "max_value": 5,
            },
            "communication_rating": {
                "required": False,
                "allow_null": True,
                "min_value": 1,
                "max_value": 5,
            },
            "comment": {"required": False, "allow_blank": True},
        }

    def validate(self, attrs):
        request = self.context["request"]
        customer = getattr(request.user, "profile", None)
        if customer is None or customer.role != "customer":
            raise serializers.ValidationError(
                "Only customers can submit farmer reviews."
            )

        order = attrs["order"]
        farmer = attrs["farmer"]
        if order.buyer_id != customer.pk:
            raise serializers.ValidationError(
                {"order": "You can review only your own orders."}
            )
        if order.status != "completed":
            raise serializers.ValidationError(
                {"order": "Only completed orders can be reviewed."}
            )
        if not order.items.filter(
            seller=farmer,
        ).exists():
            raise serializers.ValidationError(
                {"farmer": "This farmer did not supply items in this order."}
            )
        if FarmerReview.objects.filter(order=order, farmer=farmer).exists():
            raise serializers.ValidationError(
                {"detail": "You have already reviewed this farmer for this order."}
            )
        return attrs


class PublicFarmerReviewSerializer(serializers.ModelSerializer):
    reviewer_label = serializers.SerializerMethodField()
    verified_purchase = serializers.SerializerMethodField()

    class Meta:
        model = FarmerReview
        fields = [
            "id",
            "reviewer_label",
            "verified_purchase",
            "overall_rating",
            "quality_rating",
            "freshness_rating",
            "packaging_rating",
            "communication_rating",
            "comment",
            "created_at",
        ]
        read_only_fields = fields

    def get_reviewer_label(self, review):
        return "Verified customer"

    def get_verified_purchase(self, review):
        return True


class CustomerSubmittedReviewSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(read_only=True)
    farmer_id = serializers.IntegerField(read_only=True)
    farmer_name = serializers.SerializerMethodField()

    class Meta:
        model = FarmerReview
        fields = [
            "id",
            "order_id",
            "farmer_id",
            "farmer_name",
            "overall_rating",
            "is_visible",
            "created_at",
        ]
        read_only_fields = fields

    def get_farmer_name(self, review):
        full_name = " ".join(
            part.strip()
            for part in (
                review.farmer.user.first_name,
                review.farmer.user.last_name,
            )
            if part and part.strip()
        )
        return full_name or review.farmer.farm_name or review.farmer.user.username


class AdminFarmerReviewSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(read_only=True)
    farmer_id = serializers.IntegerField(read_only=True)
    customer_name = serializers.CharField(
        source="customer.user.username",
        read_only=True,
    )
    farmer_name = serializers.SerializerMethodField()
    report_count = serializers.SerializerMethodField()

    class Meta:
        model = FarmerReview
        fields = [
            "id",
            "order_id",
            "customer_name",
            "farmer_id",
            "farmer_name",
            "overall_rating",
            "quality_rating",
            "freshness_rating",
            "packaging_rating",
            "communication_rating",
            "comment",
            "is_visible",
            "report_count",
            "created_at",
        ]
        read_only_fields = fields

    def get_farmer_name(self, review):
        full_name = " ".join(
            part.strip()
            for part in (
                review.farmer.user.first_name,
                review.farmer.user.last_name,
            )
            if part and part.strip()
        )
        return full_name or review.farmer.user.username

    def get_report_count(self, review):
        report_count = getattr(review, "report_count", None)
        return (
            report_count
            if report_count is not None
            else review.reports.count()
        )


class ReviewReportCreateSerializer(serializers.Serializer):
    review = serializers.PrimaryKeyRelatedField(
        queryset=FarmerReview.objects.all(),
    )
    reason = serializers.CharField(max_length=1000)


class AdminReviewReportSerializer(serializers.ModelSerializer):
    review_id = serializers.IntegerField(read_only=True)
    reporter_name = serializers.CharField(
        source="reporter.user.username",
        read_only=True,
    )
    review_is_visible = serializers.BooleanField(
        source="review.is_visible",
        read_only=True,
    )
    order_id = serializers.IntegerField(source="review.order_id", read_only=True)
    overall_rating = serializers.IntegerField(
        source="review.overall_rating",
        read_only=True,
    )
    quality_rating = serializers.IntegerField(
        source="review.quality_rating",
        read_only=True,
    )
    freshness_rating = serializers.IntegerField(
        source="review.freshness_rating",
        read_only=True,
    )
    packaging_rating = serializers.IntegerField(
        source="review.packaging_rating",
        read_only=True,
    )
    communication_rating = serializers.IntegerField(
        source="review.communication_rating",
        read_only=True,
    )
    review_comment = serializers.CharField(
        source="review.comment",
        read_only=True,
    )
    farmer_name = serializers.SerializerMethodField()

    class Meta:
        model = ReviewReport
        fields = [
            "id",
            "review_id",
            "review_comment",
            "review_is_visible",
            "order_id",
            "overall_rating",
            "quality_rating",
            "freshness_rating",
            "packaging_rating",
            "communication_rating",
            "farmer_name",
            "reporter_name",
            "reason",
            "status",
            "created_at",
        ]
        read_only_fields = fields

    def get_farmer_name(self, report):
        return report.review.farmer.user.username


class ReviewModerationInputSerializer(serializers.Serializer):
    is_visible = serializers.BooleanField()
    reason = serializers.CharField(max_length=1000)

    def validate_reason(self, value):
        if not value.strip():
            raise serializers.ValidationError("A moderation reason is required.")
        return value.strip()


class ReviewModerationAuditSerializer(serializers.ModelSerializer):
    review_id = serializers.IntegerField(read_only=True)
    actor_name = serializers.CharField(
        source="actor.username",
        read_only=True,
    )
    review_comment = serializers.CharField(
        source="review.comment",
        read_only=True,
    )

    class Meta:
        model = ReviewModerationAudit
        fields = [
            "id",
            "review_id",
            "review_comment",
            "previous_visibility",
            "new_visibility",
            "reason",
            "actor_name",
            "created_at",
        ]
        read_only_fields = fields
