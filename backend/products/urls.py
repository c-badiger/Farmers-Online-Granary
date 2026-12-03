from django.urls import path
from .views import (
    ProductListCreateView,
    ProductDetailView,
    SmartFairPriceAdvisorView,
    FarmerQualityReportListCreateView,
    FarmerQualityReportDetailView,
    StaffQualityReportListView,
    StaffQualityReportDetailView,
    StaffQualityReportReviewView,
    PublicProductQualityView,
    QualityReportImageAccessView,
)

urlpatterns = [
    path("", ProductListCreateView.as_view(), name="product-list-create"),
    path(
        "quality-reports/",
        FarmerQualityReportListCreateView.as_view(),
        name="quality-report-list-create",
    ),
    path(
        "quality-reports/<int:pk>/",
        FarmerQualityReportDetailView.as_view(),
        name="quality-report-detail",
    ),
    path(
        "quality-reports/admin/",
        StaffQualityReportListView.as_view(),
        name="admin-quality-report-list",
    ),
    path(
        "quality-reports/admin/<int:pk>/",
        StaffQualityReportDetailView.as_view(),
        name="admin-quality-report-detail",
    ),
    path(
        "quality-reports/admin/<int:pk>/review/",
        StaffQualityReportReviewView.as_view(),
        name="admin-quality-report-review",
    ),
    path(
        "quality-images/<int:pk>/",
        QualityReportImageAccessView.as_view(),
        name="quality-report-image",
    ),
    path(
        "<int:product_id>/quality/",
        PublicProductQualityView.as_view(),
        name="product-quality",
    ),
    path("<int:pk>/", ProductDetailView.as_view(), name="product-detail"),
    path(
        "price-advisor/",
        SmartFairPriceAdvisorView.as_view(),
        name="price-advisor",
    ),
]
