import logging
from decimal import Decimal

from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from accounts.models import UserProfile

from .models import Product, QualityReport, QualityReportImage, QualityReview
from .validators import validate_quality_image
from .visual_quality import ENGINE, analyze_visual_quality


logger = logging.getLogger(__name__)


class ProductSerializer(serializers.ModelSerializer):

    seller_name = serializers.CharField(source="seller.user.username", read_only=True)
    village = serializers.CharField(source="seller.village", read_only=True)
    district = serializers.CharField(source="seller.district", read_only=True)
    farm_name = serializers.CharField(source="seller.farm_name", read_only=True)
    is_verified_farmer = serializers.SerializerMethodField()

    def get_is_verified_farmer(self, product):
        return (
            product.seller.verification_status
            == UserProfile.VerificationStatus.APPROVED
        )

    def validate(self, attrs):
        unit = attrs.get(
            "unit",
            self.instance.unit if self.instance else "kg",
        )
        quantity = attrs.get(
            "quantity",
            self.instance.quantity if self.instance else None,
        )
        if (
            unit == "piece"
            and quantity is not None
            and quantity != quantity.quantize(Decimal("0.01"))
        ):
            raise serializers.ValidationError(
                {"quantity": "Piece stock supports at most two decimal places."}
            )
        return attrs

    class Meta:
        model = Product
        fields = [
            "id",
            "seller",
            "seller_name",
            "village",
            "district",
            "farm_name",
            "is_verified_farmer",
            "name",
            "category",
            "description",
            "price",
            "quantity",
            "unit",
            "image",
            "is_available",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "seller",
            "created_at",
            "updated_at",
        ]


MAX_QUALITY_IMAGES_PER_REPORT = 5
VISUAL_QUALITY_LABEL = "Visual Quality Indicators - informational only"


def _unavailable_visual_analysis():
    return {
        "engine": ENGINE,
        "assessment_type": "informational_observations",
        "assessment_reliability": "limited",
        "status": "manual_review",
        "indicators": {"measurements": {}, "interpretations": {}},
        "warnings": [
            {
                "code": "analysis_unavailable",
                "message": "This image could not be analyzed; manual review is required.",
            }
        ],
        "limitations": [
            "Measurements describe image pixels, not product quality.",
            "No grade, certification, or food-safety conclusion is produced.",
        ],
        "manual_review_required": True,
    }


def _analyze_saved_quality_image(image, report):
    try:
        image.image.open("rb")
        try:
            return analyze_visual_quality(image.image.file)
        finally:
            image.image.close()
    except Exception as error:
        logger.warning(
            "Visual analysis failed for quality report image %s "
            "(report %s): %s",
            image.pk,
            report.pk,
            type(error).__name__,
        )
        return _unavailable_visual_analysis()


def _store_visual_analysis(report, images):
    existing_ai_result = (
        report.ai_result if isinstance(report.ai_result, dict) else {}
    )
    existing_results = existing_ai_result.get("images", [])
    if not isinstance(existing_results, list):
        existing_results = []
    analyzed_image_ids = {image.pk for image in images}
    image_results = [
        item
        for item in existing_results
        if isinstance(item, dict)
        and item.get("image_id") not in analyzed_image_ids
    ]
    for image in images:
        image_results.append(
            {
                "image_id": image.pk,
                "result": _analyze_saved_quality_image(image, report),
            }
        )

    report.ai_result = {
        "label": VISUAL_QUALITY_LABEL,
        "engine": ENGINE,
        "assessment_type": "informational_observations",
        "assessment_reliability": "limited",
        "manual_review_required": True,
        "images": image_results,
    }
    report.ai_confidence = None
    report.ai_engine = ENGINE
    report.ai_assessed_at = timezone.now()
    report.ai_manual_review_required = True
    report.save(
        update_fields=[
            "ai_result",
            "ai_confidence",
            "ai_engine",
            "ai_assessed_at",
            "ai_manual_review_required",
        ]
    )


class QualityReportImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = QualityReportImage
        fields = ["id", "image", "uploaded_at"]
        read_only_fields = fields

    def get_image(self, image):
        url = reverse("quality-report-image", kwargs={"pk": image.pk})
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class FarmerQualityReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = QualityReview
        fields = ["action", "remarks", "created_at"]
        read_only_fields = fields


class StaffQualityReviewSerializer(serializers.ModelSerializer):
    reviewer_id = serializers.IntegerField(source="reviewer.id", read_only=True)
    reviewer_username = serializers.CharField(
        source="reviewer.username",
        read_only=True,
    )

    class Meta:
        model = QualityReview
        fields = [
            "id",
            "reviewer_id",
            "reviewer_username",
            "action",
            "remarks",
            "created_at",
        ]
        read_only_fields = fields


class FarmerQualityReportSerializer(serializers.ModelSerializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    photos = serializers.ListField(
        child=serializers.ImageField(validators=[validate_quality_image]),
        write_only=True,
        required=False,
        allow_empty=False,
        max_length=MAX_QUALITY_IMAGES_PER_REPORT,
    )
    images = QualityReportImageSerializer(many=True, read_only=True)
    review_history = FarmerQualityReviewSerializer(many=True, read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    visual_quality_indicators = serializers.SerializerMethodField()

    class Meta:
        model = QualityReport
        fields = [
            "id",
            "product",
            "product_name",
            "farmer_grade",
            "harvest_date",
            "variety",
            "storage_method",
            "cleaning_status",
            "packaging_information",
            "moisture_percentage",
            "description",
            "photos",
            "images",
            "status",
            "is_verified",
            "review_history",
            "submitted_at",
            "visual_quality_indicators",
        ]
        read_only_fields = [
            "id",
            "product_name",
            "status",
            "is_verified",
            "review_history",
            "submitted_at",
            "visual_quality_indicators",
        ]

    def get_visual_quality_indicators(self, report):
        return report.ai_result

    def validate_product(self, product):
        profile = self.context["request"].user.profile
        if product.seller_id != profile.id:
            raise serializers.ValidationError(
                "You can submit quality reports only for your own products."
            )
        return product

    def validate(self, attrs):
        if self.instance:
            if self.instance.status not in (
                QualityReport.Status.PENDING_REVIEW,
                QualityReport.Status.REINSPECTION_REQUESTED,
            ):
                raise PermissionDenied(
                    "Only pending reports can be edited. Submit a new report instead."
                )
        elif not attrs.get("photos"):
            raise serializers.ValidationError(
                {"photos": "Upload at least one product photograph."}
            )
        return attrs

    def create(self, validated_data):
        photos = validated_data.pop("photos")
        product = validated_data.pop("product")

        with transaction.atomic():
            report = QualityReport.objects.create(
                product=product,
                product_name=product.name,
                farmer=self.context["request"].user.profile,
                **validated_data,
            )
            saved_images = [
                QualityReportImage.objects.create(report=report, image=photo)
                for photo in photos
            ]
            _store_visual_analysis(report, saved_images)

        return report

    def update(self, instance, validated_data):
        photos = validated_data.pop("photos", [])
        product = validated_data.get("product", instance.product)

        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(instance, field, value)
            instance.product_name = product.name

            if instance.status == QualityReport.Status.REINSPECTION_REQUESTED:
                instance.status = QualityReport.Status.PENDING_REVIEW
                instance.ai_result = {}
                instance.ai_confidence = None
                instance.ai_engine = ""
                instance.ai_assessed_at = None
                instance.ai_manual_review_required = True

            instance.save()

            saved_images = [
                QualityReportImage.objects.create(report=instance, image=photo)
                for photo in photos
            ]
            if saved_images:
                _store_visual_analysis(instance, saved_images)

        return instance


class StaffQualityReportSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(
        source="product.id",
        read_only=True,
        allow_null=True,
    )
    farmer_username = serializers.CharField(
        source="farmer.user.username",
        read_only=True,
        allow_null=True,
    )
    images = QualityReportImageSerializer(many=True, read_only=True)
    review_history = StaffQualityReviewSerializer(many=True, read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    visual_quality_indicators = serializers.SerializerMethodField()

    class Meta:
        model = QualityReport
        fields = [
            "id",
            "product_id",
            "product_name",
            "farmer_username",
            "farmer_grade",
            "harvest_date",
            "variety",
            "storage_method",
            "cleaning_status",
            "packaging_information",
            "moisture_percentage",
            "description",
            "status",
            "is_verified",
            "ai_result",
            "ai_confidence",
            "ai_engine",
            "ai_assessed_at",
            "ai_manual_review_required",
            "images",
            "review_history",
            "submitted_at",
            "visual_quality_indicators",
        ]
        read_only_fields = fields

    def get_visual_quality_indicators(self, report):
        return report.ai_result


class StaffQualityReviewCreateSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=QualityReview.Action.choices)
    remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )


class PublicQualityReportSerializer(serializers.ModelSerializer):
    farmer_submitted = serializers.SerializerMethodField()
    admin_verification = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()
    is_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = QualityReport
        fields = [
            "id",
            "farmer_submitted",
            "admin_verification",
            "is_verified",
            "images",
        ]
        read_only_fields = fields

    def to_representation(self, report):
        if not report.is_verified:
            return {
                "admin_verification": self.get_admin_verification(report),
                "is_verified": False,
            }
        return super().to_representation(report)

    def get_farmer_submitted(self, report):
        return {
            "grade": report.farmer_grade,
            "harvest_date": report.harvest_date,
            "variety": report.variety,
            "storage_method": report.storage_method,
            "cleaning_status": report.cleaning_status,
            "packaging_information": report.packaging_information,
            "moisture_percentage": report.moisture_percentage,
            "description": report.description,
        }

    def get_admin_verification(self, report):
        if report.is_verified:
            return {"status": "verified"}
        return {"status": "not_verified"}

    def get_images(self, report):
        if not report.is_verified:
            return []
        return QualityReportImageSerializer(
            report.images.all(),
            many=True,
            context=self.context,
        ).data
