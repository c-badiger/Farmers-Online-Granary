
from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from .models import UserProfile
from .services import (
    OTPVerificationError,
    get_verified_reset_user_id,
    normalize_mobile,
)
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate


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
        ]

    def create(self, validated_data):

        profile_data = {
            "role": validated_data.pop("role"),
            "mobile": validated_data.pop("mobile"),
            "village": validated_data.pop("village", ""),
            "taluk": validated_data.pop("taluk", ""),
            "district": validated_data.pop("district", ""),
        }

        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password, **validated_data
        )

        UserProfile.objects.create(user=user, **profile_data)

        return user

    def to_representation(self, instance):
        data = super().to_representation(instance)

        profile = instance.profile

        data.update({
            "role": profile.role,
            "mobile": profile.mobile,
            "village": profile.village,
            "taluk": profile.taluk,
            "district": profile.district,
        })

        return data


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
    email = serializers.EmailField(
        source="user.email", read_only=True
    )

    class Meta:
        model = UserProfile
        fields = [
            "username",
            "email",
            "role",
            "mobile",
            "village",
            "taluk",
            "district",
            "farm_name",
            "farming_type",
            "crops_grown",
            "farm_size",
            "is_verified_farmer",
            "preferred_language",
            "created_at",
        ]

        read_only_fields = [
            "role",
            "is_verified_farmer",
            "created_at",
        ]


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
