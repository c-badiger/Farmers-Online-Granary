from django.urls import path

from .views import (
    AdminFarmerReviewsView,
    AdminReviewModerationHistoryView,
    AdminReviewModerationView,
    AdminReviewReportsView,
    CustomerSubmittedReviewsView,
    FarmerReviewCreateView,
    FarmerReviewDashboardView,
    FarmerReviewReportView,
    PublicFarmerReviewsView,
)

urlpatterns = [
    path("", FarmerReviewCreateView.as_view(), name="farmer-review-create"),
    path("my/", CustomerSubmittedReviewsView.as_view(), name="my-farmer-reviews"),
    path(
        "farmer-dashboard/",
        FarmerReviewDashboardView.as_view(),
        name="farmer-review-dashboard",
    ),
    path(
        "farmers/<int:farmer_id>/",
        PublicFarmerReviewsView.as_view(),
        name="public-farmer-reviews",
    ),
    path(
        "<int:pk>/report/",
        FarmerReviewReportView.as_view(),
        name="farmer-review-report",
    ),
    path("admin/reviews/", AdminFarmerReviewsView.as_view(), name="admin-reviews"),
    path(
        "admin/reviews/<int:pk>/moderate/",
        AdminReviewModerationView.as_view(),
        name="admin-review-moderate",
    ),
    path(
        "admin/reports/",
        AdminReviewReportsView.as_view(),
        name="admin-review-reports",
    ),
    path(
        "admin/moderation-history/",
        AdminReviewModerationHistoryView.as_view(),
        name="admin-review-moderation-history",
    ),
]
