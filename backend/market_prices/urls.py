from django.urls import path
from .views import APMCGeographiesView, APMCMarketsView, APMCPriceView

urlpatterns = [
    path(
        "geographies/",
        APMCGeographiesView.as_view(),
        name="apmc-geographies",
    ),
    path("markets/", APMCMarketsView.as_view(), name="apmc-markets"),
    path("apmc/", APMCPriceView.as_view(), name="apmc-prices"),
]