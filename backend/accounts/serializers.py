
from decimal import Decimal

from rest_framework import serializers
from django.db import transaction
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from .models import FarmerVerificationAudit, UserProfile
from .services import (
    OTPVerificationError,
    get_verified_reset_user_id,
    normalize_mobile,
)
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate


VERIFICATION_CRITICAL_PROFILE_FIELDS = (
    "farm_name",
    "village",
    "taluk",
    "district",
    "farming_type",
    "crops_grown",
    "farm_size",
)


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(write_only=True, min_length=8)

    role = serializers.ChoiceField(
        choices=UserProfile.ROLE_CHOICES,
        write_only=True
    )

    mobile = serializers.CharField(max_length=15, write_only=True)

    village = serializers.CharField(
        required=False, allow_blank=True, write_only=True
    )
    taluk = serializers.CharField(
        required=False, allow_blank=True, write_only=True
    )
    district = serializers.CharField(
        required=False, allow_blank=True, write_only=True
    )
    farm_name = serializers.CharField(
        max_length=150,
        required=False,
        allow_blank=True,
        write_only=True,
    )
    farming_type = serializers.ChoiceField(
        choices=UserProfile.FARMING_TYPE_CHOICES,
        required=False,
        allow_blank=True,
        write_only=True,
    )
    crops_grown = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )
    farm_size = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
        required=False,
        write_only=True,
        error_messages={
            "min_value": "Farm size must be greater than zero acres.",
        },
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "email",
            "password",
            "role",
            "mobile",
            "village",
            "taluk",
            "district",
            "farm_name",
            "farming_type",
            "crops_grown",
            "farm_size",
        ]

    def validate(self, attrs):
        if attrs.get("role") != "farmer":
            return attrs

        required_farm_fields = (
            "farm_name",
            "village",
            "taluk",
            "district",
            "farming_type",
            "crops_grown",
            "farm_size",
        )
        errors = {
            field: "This field is required for farmer registration."
            for field in required_farm_fields
            if attrs.get(field) is None
            or (
                isinstance(attrs.get(field), str)
                and not attrs[field].strip()
            )
        }
        if errors:
            raise serializers.ValidationError(errors)

        return attrs

    def create(self, validated_data):

        profile_data = {
            "role": validated_data.pop("role"),
            "mobile": validated_data.pop("mobile"),
            "village": validated_data.pop("village", ""),
            "taluk": validated_data.pop("taluk", ""),
            "district": validated_data.pop("district", ""),
        }
        farm_profile_data = {
            field: validated_data.pop(field, default)
            for field, default in (
                ("farm_name", ""),
                ("farming_type", ""),
                ("crops_grown", ""),
                ("farm_size", None),
            )
        }
        if profile_data["role"] == "farmer":
            profile_data.update(farm_profile_data)

        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password, **validated_data
        )

        UserProfile.objects.create(user=user, **profile_data)

        return user

    def to_representation(self, instance):
        return {
            "username": instance.username,
            "role": instance.profile.role,
        }


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        user = authenticate(
            username=data["username"],
            password=data["password"]
        )

        if not user:
            raise serializers.ValidationError(
                "Invalid username or password."
            )

        token, created = Token.objects.get_or_create(user=user)

        return {
            "username": user.username,
            "role": "admin" if user.is_staff else user.profile.role,
            "token": token.key,
        }


class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        source="user.username", read_only=True
    )
    farmer_name = serializers.SerializerMethodField()
    email = serializers.EmailField(
        source="user.email", read_only=True
    )
    is_verified_farmer = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "username",
            "farmer_name",
            "email",
            "role",
            "mobile",
            "profile_picture",
            "village",
            "taluk",
            "district",
            "farm_name",
            "farming_type",
            "crops_grown",
            "farm_size",
            "is_verified_farmer",
            "verification_status",
            "is_public_profile",
            "preferred_language",
            "created_at",
        ]

        read_only_fields = [
            "role",
            "is_verified_farmer",
            "verification_status",
            "created_at",
        ]

    def get_is_verified_farmer(self, profile):
        return (
            profile.verification_status
            == UserProfile.VerificationStatus.APPROVED
        )

    def get_farmer_name(self, profile):
        name = " ".join(
            part.strip()
            for part in (profile.user.first_name, profile.user.last_name)
            if part and part.strip()
        )
        return name or profile.user.username

    def validate(self, attrs):
        if self.instance and self.instance.role != "farmer":
            farmer_fields = {
                "farm_name",
                "farming_type",
                "crops_grown",
                "farm_size",
                "village",
                "taluk",
                "district",
                "profile_picture",
                "is_public_profile",
            }
            if farmer_fields.intersection(attrs):
                raise serializers.ValidationError(
                    "Only farmers can update farm profile details."
                )
        return attrs

    def update(self, instance, validated_data):
        with transaction.atomic():
            profile = (
                UserProfile.objects.select_for_update()
                .select_related("user")
                .get(pk=instance.pk)
            )
            previous_status = profile.verification_status
            verified_details_changed = (
                profile.role == "farmer"
                and previous_status == UserProfile.VerificationStatus.APPROVED
                and any(
                    field in validated_data
                    and validated_data[field] != getattr(profile, field)
                    for field in VERIFICATION_CRITICAL_PROFILE_FIELDS
                )
            )
            old_picture = profile.profile_picture
            updated_instance = super().update(profile, validated_data)

            if verified_details_changed:
                updated_instance.verification_status = (
                    UserProfile.VerificationStatus.PENDING
                )
                updated_instance.is_verified_farmer = False
                updated_instance.save(
                    update_fields=["verification_status", "is_verified_farmer"]
                )
                FarmerVerificationAudit.objects.create(
                    farmer=updated_instance,
                    actor=updated_instance.user,
                    previous_status=previous_status,
                    new_status=UserProfile.VerificationStatus.PENDING,
                    reason=(
                        "Verified farm details were changed. "
                        "Re-verification is required."
                    ),
                )

            new_picture = updated_instance.profile_picture

        if old_picture and (
            not new_picture or old_picture.name != new_picture.name
        ):
            old_picture.delete(save=False)

        return updated_instance

    def validate_is_public_profile(self, value):
        if self.instance and self.instance.role != "farmer":
            raise serializers.ValidationError(
                "Only farmers can change profile visibility."
            )
        return value


class PublicFarmerProfileSerializer(serializers.ModelSerializer):
    display_name = serializers.SerializerMethodField()
    is_verified_farmer = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "id",
            "display_name",
            "profile_picture",
            "mobile",
            "farm_name",
            "village",
            "taluk",
            "district",
            "farming_type",
            "crops_grown",
            "farm_size",
            "is_verified_farmer",
            "is_public_profile",
        ]
        read_only_fields = fields

    def get_display_name(self, profile):
        name = " ".join(
            part.strip()
            for part in (profile.user.first_name, profile.user.last_name)
            if part and part.strip()
        )
        return name or "Farmer"

    def get_is_verified_farmer(self, profile):
        return (
            profile.verification_status
            == UserProfile.VerificationStatus.APPROVED
        )


class RequestOTPSerializer(serializers.Serializer):
    mobile = serializers.CharField(max_length=15)

    def validate_mobile(self, value):
        normalized = normalize_mobile(value)
        if not normalized:
            raise serializers.ValidationError("Mobile number is required.")
        return normalized


class VerifyOTPSerializer(serializers.Serializer):
    mobile = serializers.CharField(max_length=15)
    otp = serializers.CharField(max_length=6)

    def validate_mobile(self, value):
        normalized = normalize_mobile(value)
        if not normalized:
            raise serializers.ValidationError("Mobile number is required.")
        return normalized

    def validate_otp(self, value):
        cleaned = (value or "").strip()
        if not cleaned.isdigit() or len(cleaned) != 6:
            raise serializers.ValidationError("Enter a valid 6-digit OTP.")
        return cleaned


class ResetPasswordConfirmSerializer(serializers.Serializer):
    mobile = serializers.CharField(max_length=15)
    verification_id = serializers.CharField()
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_mobile(self, value):
        normalized = normalize_mobile(value)
        if not normalized:
            raise serializers.ValidationError("Mobile number is required.")
        return normalized

    def validate(self, data):
        if data["new_password"] != data["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": ["Passwords do not match."]}
            )

        try:
            user_id = get_verified_reset_user_id(
                data["mobile"], data["verification_id"]
            )
        except OTPVerificationError as exc:
            raise serializers.ValidationError(str(exc))

        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            raise serializers.ValidationError(
                "Verification session is invalid or has expired."
            )

        try:
            validate_password(data["new_password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": list(exc.messages)})

        data["user"] = user
        return data
