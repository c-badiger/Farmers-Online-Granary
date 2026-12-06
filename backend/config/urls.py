
import mimetypes

from django.urls import path, include, re_path
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static

from products.views import QualityReportMediaPathView

mimetypes.add_type("image/webp", ".webp")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/accounts/", include("accounts.urls")),
    path("api/products/", include("products.urls")),
    path("api/orders/", include("orders.urls")),
    path("api/reviews/", include("reviews.urls")),
    path("api/market-prices/", include("market_prices.urls")),

    # Harvest Demand Planner
    path("api/harvest-planner/", include("harvest_planner.urls")),

    # Friend's new features
    path("api/fpos/", include("fpos.urls")),
    path("api/farming-assistant/", include("farming_assistant.urls")),
    path(
        "api/supermarket-prices/",
        include("supermarket_prices.urls"),
    ),

    re_path(
        r"^media/quality_reports/(?P<path>.+)$",
        QualityReportMediaPathView.as_view(),
        name="quality-report-media",
    ),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL + "profile_pictures/",
        document_root=settings.MEDIA_ROOT / "profile_pictures",
    )
    urlpatterns += static(
        settings.MEDIA_URL + "products/",
        document_root=settings.MEDIA_ROOT / "products",
    )
