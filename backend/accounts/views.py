
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import (
    RegisterSerializer,
    LoginSerializer,
    ProfileSerializer,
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


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return Response(serializer.validated_data)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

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
