import mimetypes

from django.http import FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from market_prices.views import APMCPriceView
from .price_advisor import calculate_fair_price

from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAdminUser
from django.db import transaction

from .models import Product, QualityReport, QualityReportImage, QualityReview
from .permissions import IsFarmer
from .serializers import (
    FarmerQualityReportSerializer,
    ProductSerializer,
    PublicQualityReportSerializer,
    StaffQualityReportSerializer,
    StaffQualityReviewCreateSerializer,
    StaffQualityReviewSerializer,
)


class ProductListCreateView(generics.ListCreateAPIView):
    serializer_class = ProductSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        # Farmer's own inventory: include available and unavailable products
        if (
            self.request.query_params.get("mine") == "true"
            and self.request.user.is_authenticated
        ):
            profile = self.request.user.profile

            if profile.role == "farmer":
                return Product.objects.filter(seller=profile)

        # Public marketplace: only available products
        queryset = Product.objects.filter(is_available=True)

        search = self.request.query_params.get("search")
        category = self.request.query_params.get("category")
        district = self.request.query_params.get("district")
        min_price = self.request.query_params.get("min_price")
        max_price = self.request.query_params.get("max_price")
        ordering = self.request.query_params.get("ordering")

        if search:
            queryset = queryset.filter(name__icontains=search)

        if category:
            queryset = queryset.filter(category=category)

        if district:
            queryset = queryset.filter(seller__district__icontains=district)

        if min_price:
            queryset = queryset.filter(price__gte=min_price)

        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        if ordering in ["price", "-price"]:
            queryset = queryset.order_by(ordering)

        seller_id = self.request.query_params.get("seller_id")
        if seller_id is not None:
            try:
                seller_id = int(seller_id)
            except ValueError:
                return queryset.none()
            if seller_id < 1:
                return queryset.none()
            queryset = queryset.filter(seller_id=seller_id)

        return queryset

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]

        return [IsAuthenticated()]

    def perform_create(self, serializer):
        profile = self.request.user.profile

        if profile.role != "farmer":
            raise PermissionDenied("Only farmers can add products.")

        serializer.save(seller=profile)


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProductSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]

        return [IsAuthenticated()]

    def get_queryset(self):
        # Public product detail: available products only
        if self.request.method == "GET":
            return Product.objects.filter(is_available=True)

        # Farmers can manage their own products,
        # including products marked unavailable
        return Product.objects.filter(seller=self.request.user.profile)


class SmartFairPriceAdvisorView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        profile = request.user.profile

        if profile.role != "farmer":
            raise PermissionDenied("Only farmers can use the Fair Price Advisor.")

        product_id = request.data.get("product_id")

        if not product_id:
            return Response(
                {"error": "Product ID is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            product = Product.objects.get(
                id=product_id,
                seller=profile,
            )
        except Product.DoesNotExist:
            return Response(
                {"error": "Product not found in your inventory."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            fields = [
                "production_cost",
                "harvesting_cost",
                "packaging_cost",
                "transport_cost",
                "desired_profit",
            ]

            values = {}

            for field in fields:
                value = request.data.get(field)

                if value is None or value == "":
                    return Response(
                        {"error": f"{field} is required."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                values[field] = value

            # Reuse the existing APMC endpoint's response structure.
            apmc_response = APMCPriceView().get(request).data

            if "prices" not in apmc_response:
                return Response(
                    {
                        "error": "Unable to retrieve APMC market prices.",
                        "details": apmc_response.get("error", ""),
                    },
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            result = calculate_fair_price(
                product_name=product.name,
                production_cost=values["production_cost"],
                harvesting_cost=values["harvesting_cost"],
                packaging_cost=values["packaging_cost"],
                transport_cost=values["transport_cost"],
                desired_profit=values["desired_profit"],
                apmc_response=apmc_response,
            )

            return Response(result, status=status.HTTP_200_OK)

        except (ValueError, TypeError, ArithmeticError) as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_400_BAD_REQUEST,
            )


class FarmerQualityReportListCreateView(generics.ListCreateAPIView):
    serializer_class = FarmerQualityReportSerializer
    permission_classes = [IsFarmer]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return (
            QualityReport.objects.filter(farmer=self.request.user.profile)
            .select_related("product", "farmer")
            .prefetch_related("images", "review_history")
        )


class FarmerQualityReportDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = FarmerQualityReportSerializer
    permission_classes = [IsFarmer]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return (
            QualityReport.objects.filter(farmer=self.request.user.profile)
            .select_related("product", "farmer")
            .prefetch_related("images", "review_history")
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        with transaction.atomic():
            report = get_object_or_404(
                QualityReport.objects.filter(
                    farmer=self.request.user.profile,
                ).select_for_update(),
                pk=kwargs["pk"],
            )
            serializer = self.get_serializer(
                report,
                data=request.data,
                partial=partial,
            )
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
        return Response(serializer.data)


class StaffQualityReportListView(generics.ListAPIView):
    serializer_class = StaffQualityReportSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get_queryset(self):
        queryset = (
            QualityReport.objects.select_related(
                "product",
                "farmer__user",
            )
            .prefetch_related(
                "images",
                "review_history__reviewer",
            )
        )
        requested_status = self.request.query_params.get(
            "status",
            QualityReport.Status.PENDING_REVIEW,
        )
        if requested_status == "all":
            return queryset
        if requested_status not in QualityReport.Status.values:
            raise ValidationError({"status": "Unknown quality report status."})
        return queryset.filter(status=requested_status)


class StaffQualityReportDetailView(generics.RetrieveAPIView):
    serializer_class = StaffQualityReportSerializer
    permission_classes = [IsAuthenticated, IsAdminUser]
    queryset = (
        QualityReport.objects.select_related("product", "farmer__user")
        .prefetch_related("images", "review_history__reviewer")
    )


class StaffQualityReportReviewView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request, pk):
        with transaction.atomic():
            report = get_object_or_404(
                QualityReport.objects.select_for_update(),
                pk=pk,
            )
            serializer = StaffQualityReviewCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            action = serializer.validated_data["action"]

            if report.status == QualityReport.Status.APPROVED:
                if action != QualityReview.Action.REINSPECTION_REQUESTED:
                    raise ValidationError(
                        {
                            "action": (
                                "An approved report can only be sent for reinspection."
                            )
                        }
                    )
            elif report.status != QualityReport.Status.PENDING_REVIEW:
                raise ValidationError(
                    {"status": "Only pending reports can be reviewed."}
                )

            review = QualityReview.objects.create(
                report=report,
                reviewer=request.user,
                action=action,
                remarks=serializer.validated_data.get("remarks", ""),
            )
            report.status = action
            report.save(update_fields=["status"])

        report = (
            QualityReport.objects.select_related("product", "farmer__user")
            .prefetch_related("images", "review_history__reviewer")
            .get(pk=report.pk)
        )
        return Response(
            {
                "report": StaffQualityReportSerializer(
                    report,
                    context={"request": request},
                ).data,
                "review": StaffQualityReviewSerializer(
                    review,
                    context={"request": request},
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )


class PublicProductQualityView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, product_id):
        product = get_object_or_404(
            Product.objects.filter(is_available=True),
            pk=product_id,
        )
        report = (
            QualityReport.objects.filter(product=product)
            .prefetch_related("images")
            .first()
        )
        return Response(
            {
                "product_id": product.id,
                "quality_report": (
                    PublicQualityReportSerializer(
                        report,
                        context={"request": request},
                    ).data
                    if report
                    else None
                ),
            }
        )


def _serve_quality_image(request, image):
    report = image.report
    allowed = report.is_verified

    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        allowed = (
            allowed
            or request.user.is_staff
            or (profile is not None and profile.pk == report.farmer_id)
        )

    if not allowed:
        raise PermissionDenied("You do not have access to this quality photograph.")
    if not image.image.storage.exists(image.image.name):
        raise Http404("Quality photograph not found.")

    content_type = mimetypes.guess_type(image.image.name)[0] or "application/octet-stream"
    return FileResponse(image.image.open("rb"), content_type=content_type)


class QualityReportImageAccessView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        image = get_object_or_404(
            QualityReportImage.objects.select_related(
                "report",
                "report__farmer",
            ),
            pk=pk,
        )
        return _serve_quality_image(request, image)


class QualityReportMediaPathView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, path):
        image = get_object_or_404(
            QualityReportImage.objects.select_related(
                "report",
                "report__farmer",
            ),
            image=f"quality_reports/{path}",
        )
        return _serve_quality_image(request, image)
