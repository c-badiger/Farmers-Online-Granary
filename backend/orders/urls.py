from django.urls import path

from .views import (
    OrderCreateView,
    FarmerIncomingOrdersView,
    CustomerOrderHistoryView,
    FarmerOrderStatusView,
    CustomerCancelOrderView,
    RazorpayPaymentInitiateView,
    RazorpayPaymentVerifyView,
    OrderPaymentStatusView,
    RazorpayWebhookView,
)

urlpatterns = [
    path("create/", OrderCreateView.as_view(), name="order-create"),
    path("farmer/", FarmerIncomingOrdersView.as_view(), name="farmer-orders"),
    path("customer/", CustomerOrderHistoryView.as_view(), name="customer-orders"),
    path(
        "item/<int:pk>/status/",
        FarmerOrderStatusView.as_view(),
        name="farmer-order-status",
    ),
    path(
        "<int:pk>/cancel/",
        CustomerCancelOrderView.as_view(),
        name="customer-cancel-order",
    ),
    path(
        "<int:pk>/payment/initiate/",
        RazorpayPaymentInitiateView.as_view(),
        name="razorpay-payment-initiate",
    ),
    path(
        "<int:pk>/payment/verify/",
        RazorpayPaymentVerifyView.as_view(),
        name="razorpay-payment-verify",
    ),
    path(
        "<int:pk>/payment/status/",
        OrderPaymentStatusView.as_view(),
        name="order-payment-status",
    ),
    path(
        "payment/razorpay/webhook/",
        RazorpayWebhookView.as_view(),
        name="razorpay-payment-webhook",
    ),
]