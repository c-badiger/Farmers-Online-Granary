import mimetypes
from django.urls import path, include, re_path
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from products.views import QualityReportMediaPathView

mimetypes.add_type("image/webp", ".webp")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/accounts/", include("accounts.urls")),
    path("api/products/", include("products.urls")),
    path("api/orders/", include("orders.urls")),
    path("api/market-prices/", include("market_prices.urls")),
    path("api/harvest-planner/", include("harvest_planner.urls")),
    re_path(
        r"^media/quality_reports/(?P<path>.+)$",
        QualityReportMediaPathView.as_view(),
        name="quality-report-media",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
