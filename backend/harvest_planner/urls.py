
from django.urls import path

from .views import (
    HarvestPlanListCreateView,
    HarvestPlanDetailView,
    ProductDemandPredictionView,
    CustomerHarvestPlanListView,
    CustomerHarvestBookingListCreateView,
    FarmerHarvestBookingListView,
    FarmerHarvestBookingStatusView,
    FarmerHarvestBookingDeliveryStatusView,
    CustomerHarvestBookingCancelView,
)

from .payment_views import (
    HarvestBookingPaymentInitiateView,
    HarvestBookingPaymentVerifyView,
    HarvestBookingPaymentStatusView,
)


urlpatterns = [
    path(
        "",
        HarvestPlanListCreateView.as_view(),
        name="harvest-plan-list-create",
    ),
    path(
        "<int:pk>/",
        HarvestPlanDetailView.as_view(),
        name="harvest-plan-detail",
    ),
    path(
        "demand-predictions/",
        ProductDemandPredictionView.as_view(),
        name="product-demand-predictions",
    ),
    path(
        "customer/",
        CustomerHarvestPlanListView.as_view(),
        name="customer-harvest-plan-list",
    ),

    # Customer advance bookings
    path(
        "bookings/",
        CustomerHarvestBookingListCreateView.as_view(),
        name="customer-harvest-bookings",
    ),
    path(
        "bookings/<int:pk>/cancel/",
        CustomerHarvestBookingCancelView.as_view(),
        name="customer-harvest-booking-cancel",
    ),

    # Advance booking payment
    path(
        "bookings/<int:pk>/payment/initiate/",
        HarvestBookingPaymentInitiateView.as_view(),
        name="harvest-booking-payment-initiate",
    ),
    path(
        "bookings/<int:pk>/payment/verify/",
        HarvestBookingPaymentVerifyView.as_view(),
        name="harvest-booking-payment-verify",
    ),
    path(
        "bookings/<int:pk>/payment/status/",
        HarvestBookingPaymentStatusView.as_view(),
        name="harvest-booking-payment-status",
    ),

    # Farmer booking management
    path(
        "farmer-bookings/",
        FarmerHarvestBookingListView.as_view(),
        name="farmer-harvest-bookings",
    ),
    path(
        "farmer-bookings/<int:pk>/",
        FarmerHarvestBookingStatusView.as_view(),
        name="farmer-harvest-booking-status",
    ),
    path(
        "farmer-bookings/<int:pk>/delivery-status/",
        FarmerHarvestBookingDeliveryStatusView.as_view(),
        name="farmer-harvest-booking-delivery-status",
    ),
]
