
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    ProfileSerializer,
    PublicFarmerProfileSerializer,
    RequestOTPSerializer,
    VerifyOTPSerializer,
    ResetPasswordConfirmSerializer,
)
from .services import (
    OTPRateLimitError,
    OTPVerificationError,
    clear_password_reset_state,
    request_password_reset_otp,
    verify_password_reset_otp,
)
from .models import UserProfile


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.validated_data)


class PublicFarmerListView(generics.ListAPIView):
    serializer_class = PublicFarmerProfileSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        queryset = UserProfile.objects.filter(
            role="farmer",
            is_public_profile=True,
        ).select_related("user")

        search = self.request.query_params.get("search", "").strip()
        for term in search.split():
            queryset = queryset.filter(
                Q(user__first_name__icontains=term)
                | Q(user__last_name__icontains=term)
                | Q(farm_name__icontains=term)
                | Q(village__icontains=term)
                | Q(district__icontains=term)
            )

        district = self.request.query_params.get("district", "").strip()
        if district:
            queryset = queryset.filter(district__iexact=district)

        farming_type = self.request.query_params.get("farming_type", "").strip()
        if farming_type:
            queryset = queryset.filter(farming_type=farming_type)

        crop = self.request.query_params.get("crop", "").strip()
        if crop:
            queryset = queryset.filter(crops_grown__icontains=crop)

        return queryset.order_by("farm_name", "pk")


class PublicFarmerDetailView(generics.RetrieveAPIView):
    serializer_class = PublicFarmerProfileSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return UserProfile.objects.filter(
            role="farmer",
            is_public_profile=True,
        ).select_related("user")


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def get_object(self):
        return self.request.user.profile


class RequestOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RequestOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            request_password_reset_otp(serializer.validated_data["mobile"])
        except OTPRateLimitError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        return Response(
            {"detail": "If this mobile number is registered, an OTP has been sent."},
            status=status.HTTP_200_OK,
        )


class VerifyOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            verification_id = verify_password_reset_otp(
                serializer.validated_data["mobile"],
                serializer.validated_data["otp"],
            )
        except OTPVerificationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "detail": "OTP verified successfully.",
                "verification_id": verification_id,
            },
            status=status.HTTP_200_OK,
        )


class ResetPasswordConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]
        mobile = serializer.validated_data["mobile"]

        user.set_password(serializer.validated_data["new_password"])
        user.save()

        clear_password_reset_state(mobile)
        Token.objects.filter(user=user).delete()

        return Response(
            {
                "detail": "Password has been reset successfully. Please log in with your new password."
            },
            status=status.HTTP_200_OK,
        )
