from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.views import APIView

from django.shortcuts import get_object_or_404
from django.utils import timezone

from products.models import Product
from .fetching import initiate_fetch
from .models import Supermarket, SupermarketPrice
from .providers import PROVIDERS, serialize_provider
from .serializers import (
    RetailPriceFetchSerializer,
    PublicSupermarketPriceQuerySerializer,
    PublicSupermarketPriceSerializer,
    SupermarketPriceFilterSerializer,
    SupermarketPriceSerializer,
    SupermarketSerializer,
)


class AdminAPIViewMixin:
    permission_classes = [IsAuthenticated, IsAdminUser]


class RetailPriceProviderListView(AdminAPIViewMixin, APIView):
    def get(self, request):
        return Response(
            [
                serialize_provider(provider)
                for provider in PROVIDERS.values()
            ]
        )


class RetailPriceFetchView(AdminAPIViewMixin, APIView):
    def post(self, request):
        serializer = RetailPriceFetchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        provider_slug = serializer.validated_data.pop("provider")
        result = initiate_fetch(provider_slug, serializer.validated_data)
        return Response(
            result,
            status=status.HTTP_409_CONFLICT,
        )


class PublicSupermarketPriceListView(APIView):
    permission_classes = [AllowAny]
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        query_serializer = PublicSupermarketPriceQuerySerializer(
            data=request.query_params
        )
        query_serializer.is_valid(raise_exception=True)
        filters = query_serializer.validated_data
        product = get_object_or_404(Product, pk=filters["product_id"])

        matched_prices = SupermarketPrice.objects.filter(
            matched_product=product,
        )
        matched_count = matched_prices.count()
        match_status = "matched" if matched_count else "unmatched"

        active_queryset = matched_prices.filter(is_active=True)
        active_count = active_queryset.count()
        location_queryset = active_queryset
        for field in ("state", "district", "pincode"):
            if field in filters:
                lookup = field
                if field in ("state", "district"):
                    lookup = f"{field}__iexact"
                location_queryset = location_queryset.filter(
                    **{lookup: filters[field]}
                )

        location_matched_count = location_queryset.count()
        queryset = location_queryset
        if "price_type" in filters:
            queryset = queryset.filter(price_type=filters["price_type"])

        candidates = list(queryset.select_related("supermarket"))
        as_of = timezone.now()
        expired_count = sum(
            price.get_freshness_status(as_of)
            == SupermarketPrice.FreshnessStatus.EXPIRED
            for price in candidates
        )
        prices = [
            price
            for price in candidates
            if price.get_freshness_status(as_of)
            != SupermarketPrice.FreshnessStatus.EXPIRED
        ]
        return Response(
            {
                "product": {
                    "id": product.pk,
                    "name": product.name,
                    "unit": product.unit,
                },
                "applied_filters": {
                    field: filters.get(field)
                    for field in ("state", "district", "pincode", "price_type")
                },
                "match_status": match_status,
                "record_counts": {
                    "matched": matched_count,
                    "active": active_count,
                    "location_matched": location_matched_count,
                    "filtered": len(candidates),
                    "expired": expired_count,
                    "eligible": len(prices),
                },
                "result_count": len(prices),
                "prices": PublicSupermarketPriceSerializer(
                    prices,
                    many=True,
                    context={"as_of": as_of},
                ).data,
            }
        )


class SupermarketListCreateView(AdminAPIViewMixin, generics.ListCreateAPIView):
    serializer_class = SupermarketSerializer
    queryset = Supermarket.objects.all()
    http_method_names = ["get", "post", "head", "options"]


class SupermarketDetailView(AdminAPIViewMixin, generics.RetrieveUpdateAPIView):
    serializer_class = SupermarketSerializer
    queryset = Supermarket.objects.all()
    http_method_names = ["get", "patch", "head", "options"]


class SupermarketPriceListCreateView(
    AdminAPIViewMixin,
    generics.ListCreateAPIView,
):
    serializer_class = SupermarketPriceSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        filter_serializer = SupermarketPriceFilterSerializer(
            data=self.request.query_params
        )
        filter_serializer.is_valid(raise_exception=True)
        filters = filter_serializer.validated_data

        queryset = SupermarketPrice.objects.select_related("supermarket")
        if "supermarket" in filters:
            queryset = queryset.filter(supermarket_id=filters["supermarket"])
        if "product_name" in filters:
            queryset = queryset.filter(
                product_name__icontains=filters["product_name"]
            )
        if "state" in filters:
            queryset = queryset.filter(state__icontains=filters["state"])
        if "district" in filters:
            queryset = queryset.filter(
                district__icontains=filters["district"]
            )
        if "price_type" in filters:
            queryset = queryset.filter(price_type=filters["price_type"])
        if "is_active" in self.request.query_params:
            queryset = queryset.filter(is_active=filters["is_active"])
        return queryset


class SupermarketPriceDetailView(
    AdminAPIViewMixin,
    generics.RetrieveUpdateAPIView,
):
    serializer_class = SupermarketPriceSerializer
    queryset = SupermarketPrice.objects.select_related("supermarket")
    http_method_names = ["get", "patch", "head", "options"]
