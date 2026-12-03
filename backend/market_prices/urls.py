from django.urls import path
from .views import APMCPriceView

urlpatterns = [
    path("apmc/", APMCPriceView.as_view(), name="apmc-prices"),
]