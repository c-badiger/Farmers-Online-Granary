from django.urls import path

from .views import (
    RetailPriceFetchView,
    RetailPriceProviderListView,
    PublicSupermarketPriceListView,
    SupermarketDetailView,
    SupermarketListCreateView,
    SupermarketPriceDetailView,
    SupermarketPriceListCreateView,
)

urlpatterns = [
    path(
        "public/prices/",
        PublicSupermarketPriceListView.as_view(),
        name="public-supermarket-price-list",
    ),
    path(
        "providers/",
        RetailPriceProviderListView.as_view(),
        name="retail-price-provider-list",
    ),
    path(
        "fetch/",
        RetailPriceFetchView.as_view(),
        name="retail-price-fetch",
    ),
    path(
        "supermarkets/",
        SupermarketListCreateView.as_view(),
        name="supermarket-list",
    ),
    path(
        "supermarkets/<int:pk>/",
        SupermarketDetailView.as_view(),
        name="supermarket-detail",
    ),
    path(
        "prices/",
        SupermarketPriceListCreateView.as_view(),
        name="price-list",
    ),
    path(
        "prices/<int:pk>/",
        SupermarketPriceDetailView.as_view(),
        name="price-detail",
    ),
]
