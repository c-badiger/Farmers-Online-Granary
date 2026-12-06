from django.urls import path
from .views import (
    RegisterView,
    LoginView,
    ProfileView,
    PublicFarmerListView,
    PublicFarmerDetailView,
    RequestOTPView,
    VerifyOTPView,
    ResetPasswordConfirmView,
)
from .verification_views import (
    AdminFarmerVerificationDecisionView,
    AdminFarmerVerificationDetailView,
    AdminFarmerVerificationListView,
    FarmerVerificationDocumentDownloadView,
    FarmerVerificationDocumentUploadView,
    FarmerVerificationView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path(
        "verification/",
        FarmerVerificationView.as_view(),
        name="farmer-verification",
    ),
    path(
        "verification/documents/",
        FarmerVerificationDocumentUploadView.as_view(),
        name="farmer-verification-document-upload",
    ),
    path(
        "verification/documents/<int:pk>/download/",
        FarmerVerificationDocumentDownloadView.as_view(),
        name="farmer-verification-document-download",
    ),
    path(
        "admin/farmer-verifications/",
        AdminFarmerVerificationListView.as_view(),
        name="admin-farmer-verifications",
    ),
    path(
        "admin/farmer-verifications/<int:pk>/",
        AdminFarmerVerificationDetailView.as_view(),
        name="admin-farmer-verification-detail",
    ),
    path(
        "admin/farmer-verifications/<int:pk>/decision/",
        AdminFarmerVerificationDecisionView.as_view(),
        name="admin-farmer-verification-decision",
    ),
    path("farmers/", PublicFarmerListView.as_view(), name="public-farmer-list"),
    path(
        "farmers/<int:pk>/",
        PublicFarmerDetailView.as_view(),
        name="public-farmer-detail",
    ),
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