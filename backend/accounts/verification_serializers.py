import os

from rest_framework import serializers

from .models import (
    FarmerVerificationAudit,
    FarmerVerificationDocument,
    UserProfile,
)


class FarmerVerificationDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = FarmerVerificationDocument
        fields = [
            "id",
            "original_filename",
            "status",
            "uploaded_at",
            "reviewed_at",
        ]
        read_only_fields = fields


class FarmerVerificationDocumentUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = FarmerVerificationDocument
        fields = ["file"]

    def create(self, validated_data):
        uploaded_file = validated_data["file"]
        return FarmerVerificationDocument.objects.create(
            farmer=self.context["request"].user.profile,
            original_filename=os.path.basename(uploaded_file.name)[:255],
            **validated_data,
        )


class FarmerVerificationAuditSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(
        source="actor.username",
        read_only=True,
    )

    class Meta:
        model = FarmerVerificationAudit
        fields = [
            "id",
            "previous_status",
            "new_status",
            "reason",
            "actor_name",
            "created_at",
        ]
        read_only_fields = fields


class AdminFarmerVerificationSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    farmer_name = serializers.SerializerMethodField()
    mobile = serializers.CharField(read_only=True)
    village = serializers.CharField(read_only=True)
    taluk = serializers.CharField(read_only=True)
    district = serializers.CharField(read_only=True)
    farm_name = serializers.CharField(read_only=True)
    farming_type = serializers.CharField(read_only=True)
    crops_grown = serializers.CharField(read_only=True)
    farm_size = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        allow_null=True,
        read_only=True,
    )
    verification_status = serializers.CharField(read_only=True)
    latest_reason = serializers.SerializerMethodField()
    documents = FarmerVerificationDocumentSerializer(
        source="verification_documents",
        many=True,
        read_only=True,
    )
    history = FarmerVerificationAuditSerializer(
        source="verification_history",
        many=True,
        read_only=True,
    )

    def get_farmer_name(self, profile):
        full_name = " ".join(
            part.strip()
            for part in (profile.user.first_name, profile.user.last_name)
            if part and part.strip()
        )
        return full_name or profile.user.username

    def get_latest_reason(self, profile):
        latest = next(iter(profile.verification_history.all()), None)
        return latest.reason if latest else ""


class FarmerVerificationDecisionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=UserProfile.VerificationStatus.choices,
    )
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )
