from django.urls import path

from .views import (
    AdminFPOJoinRequestListView,
    AdminFPORegistrationListView,
    AdminFPORegistrationReviewView,
    FPOJoinRequestListCreateView,
    FPOJoinRequestReviewView,
    FPORegistrationDocumentView,
    FarmerFPOJoinRequestListView,
    FarmerFPORegistrationListCreateView,
    PublicFPODetailView,
    PublicFPOListView,
)


urlpatterns = [
    path("", PublicFPOListView.as_view(), name="fpo-public-list"),
    path("registrations/", FarmerFPORegistrationListCreateView.as_view(), name="fpo-registration-list-create"),
    path(
        "registrations/<int:pk>/document/",
        FPORegistrationDocumentView.as_view(),
        name="fpo-registration-document",
    ),
    path(
        "registrations/admin/",
        AdminFPORegistrationListView.as_view(),
        name="fpo-admin-registration-list",
    ),
    path(
        "registrations/admin/<int:pk>/review/",
        AdminFPORegistrationReviewView.as_view(),
        name="fpo-admin-registration-review",
    ),
    path("join-requests/mine/", FarmerFPOJoinRequestListView.as_view(), name="fpo-my-join-requests"),
    path(
        "join-requests/admin/",
        AdminFPOJoinRequestListView.as_view(),
        name="fpo-admin-join-request-list",
    ),
    path(
        "join-requests/<int:pk>/review/",
        FPOJoinRequestReviewView.as_view(),
        name="fpo-join-request-review",
    ),
    path(
        "<int:fpo_id>/join-requests/",
        FPOJoinRequestListCreateView.as_view(),
        name="fpo-join-requests",
    ),
    path("<int:pk>/", PublicFPODetailView.as_view(), name="fpo-public-detail"),
]
