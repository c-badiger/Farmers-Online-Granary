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
        match_status = (
            "matched" if matched_prices.exists() else "unmatched"
        )

        queryset = matched_prices.filter(is_active=True).select_related(
            "supermarket",
        )
        for field in ("state", "district", "pincode", "price_type"):
            if field in filters:
                queryset = queryset.filter(**{field: filters[field]})

        as_of = timezone.now()
        prices = [
            price
            for price in queryset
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
