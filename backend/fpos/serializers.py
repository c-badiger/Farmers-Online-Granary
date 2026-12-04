from django.urls import reverse
from rest_framework import serializers

from accounts.models import UserProfile
from .models import FPO, FPOJoinRequest


class PublicFPOSerializer(serializers.ModelSerializer):
    class Meta:
        model = FPO
        fields = [
            "id",
            "name",
            "description",
            "legal_organisation_type",
            "district",
            "taluk",
            "village",
            "main_crops",
            "contact_mobile",
            "contact_email",
            "authorised_person_name",
            "created_at",
        ]
        read_only_fields = fields


class FPORegistrationSerializer(serializers.ModelSerializer):
    main_crops = serializers.ListField(
        child=serializers.CharField(max_length=100),
        allow_empty=False,
        max_length=30,
    )
    registration_document = serializers.FileField(write_only=True)
    registration_document_url = serializers.SerializerMethodField()
    reviewed_by = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = FPO
        fields = [
            "id",
            "name",
            "description",
            "legal_organisation_type",
            "registration_number",
            "district",
            "taluk",
            "village",
            "main_crops",
            "contact_mobile",
            "contact_email",
            "authorised_person_name",
            "authorised_person_mobile",
            "registration_document",
            "registration_document_url",
            "status",
            "admin_review_remarks",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "registration_document_url",
            "status",
            "admin_review_remarks",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        ]

    def validate_main_crops(self, value):
        crops = []
        seen = set()
        for crop in value:
            crop = crop.strip()
            if not crop:
                raise serializers.ValidationError("Crop names cannot be blank.")
            if crop.casefold() not in seen:
                crops.append(crop)
                seen.add(crop.casefold())
        return crops

    def get_registration_document_url(self, obj):
        request = self.context.get("request")
        url = reverse("fpo-registration-document", kwargs={"pk": obj.pk})
        return request.build_absolute_uri(url) if request else url

    def create(self, validated_data):
        request = self.context["request"]
        return FPO.objects.create(
            submitted_by=request.user.profile,
            status=FPO.Status.PENDING,
            **validated_data,
        )


class FPORegistrationReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[FPO.Status.APPROVED, FPO.Status.REJECTED],
    )
    remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=4000,
    )


class FPOJoinRequestCreateSerializer(serializers.ModelSerializer):
    fpo_name = serializers.CharField(source="fpo.name", read_only=True)
    reviewed_by = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = FPOJoinRequest
        fields = [
            "id",
            "fpo",
            "fpo_name",
            "message",
            "status",
            "review_remarks",
            "reviewed_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "fpo",
            "fpo_name",
            "status",
            "review_remarks",
            "reviewed_by",
            "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "message": {"required": False, "allow_blank": True},
        }

    def validate(self, attrs):
        fpo = self.context["fpo"]
        farmer = self.context["request"].user.profile
        if fpo.status != FPO.Status.APPROVED:
            raise serializers.ValidationError(
                {"fpo": "Join requests are only available for approved FPOs."}
            )
        if fpo.submitted_by_id == farmer.pk:
            raise serializers.ValidationError(
                {"fpo": "You cannot request to join your own FPO."}
            )
        existing = FPOJoinRequest.objects.filter(fpo=fpo, farmer=farmer)
        if existing.filter(status=FPOJoinRequest.Status.PENDING).exists():
            raise serializers.ValidationError(
                {"detail": "A pending join request already exists."}
            )
        if existing.filter(status=FPOJoinRequest.Status.APPROVED).exists():
            raise serializers.ValidationError(
                {"detail": "You are already an approved member of this FPO."}
            )
        return attrs

    def create(self, validated_data):
        return FPOJoinRequest.objects.create(
            fpo=self.context["fpo"],
            farmer=self.context["request"].user.profile,
            **validated_data,
        )


class FPOJoinRequestStatusSerializer(serializers.ModelSerializer):
    fpo_name = serializers.CharField(source="fpo.name", read_only=True)
    reviewed_by = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = FPOJoinRequest
        fields = [
            "id",
            "fpo",
            "fpo_name",
            "message",
            "status",
            "review_remarks",
            "reviewed_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class FPOJoinRequestReviewListSerializer(serializers.ModelSerializer):
    fpo_name = serializers.CharField(source="fpo.name", read_only=True)
    farmer_username = serializers.CharField(
        source="farmer.user.username",
        read_only=True,
    )
    farmer_name = serializers.CharField(
        source="farmer.user.get_full_name",
        read_only=True,
    )
    farmer_mobile = serializers.CharField(source="farmer.mobile", read_only=True)
    reviewed_by = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = FPOJoinRequest
        fields = [
            "id",
            "fpo",
            "fpo_name",
            "farmer",
            "farmer_username",
            "farmer_name",
            "farmer_mobile",
            "message",
            "status",
            "reviewed_by",
            "review_remarks",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class FPOJoinRequestReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=[FPOJoinRequest.Status.APPROVED, FPOJoinRequest.Status.REJECTED],
    )
    remarks = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=4000,
    )
