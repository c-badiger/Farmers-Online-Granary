from django.urls import path
from .views import (
    RegisterView,
    LoginView,
    ProfileView,
    RequestOTPView,
    VerifyOTPView,
    ResetPasswordConfirmView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path(
        "password-reset/request-otp/",
        RequestOTPView.as_view(),
        name="password-reset-request-otp",
    ),
    path(
        "password-reset/verify-otp/",
        VerifyOTPView.as_view(),
        name="password-reset-verify-otp",
    ),
    path(
        "password-reset/confirm/",
        ResetPasswordConfirmView.as_view(),
        name="password-reset-confirm",
    ),
]