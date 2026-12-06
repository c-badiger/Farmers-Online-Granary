from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import UserProfile

from .models import FarmerReview, ReviewModerationAudit, ReviewReport
from .serializers import (
    AdminFarmerReviewSerializer,
    AdminReviewReportSerializer,
    CustomerSubmittedReviewSerializer,
    FarmerReviewCreateSerializer,
    PublicFarmerReviewSerializer,
    ReviewModerationAuditSerializer,
    ReviewModerationInputSerializer,
    ReviewReportCreateSerializer,
)

RATING_FIELDS = {
    "overall": "overall_rating",
    "quality": "quality_rating",
    "freshness": "freshness_rating",
    "packaging": "packaging_rating",
    "communication": "communication_rating",
}


def _require_profile(request, role=None):
    profile = getattr(request.user, "profile", None)
    if profile is None or (role and profile.role != role):
        if role:
            raise PermissionDenied(f"Only {role}s can access this endpoint.")
        raise PermissionDenied("A customer or farmer profile is required.")
    return profile


def _rating_averages(queryset):
    aggregate = queryset.aggregate(
        **{
            f"{name}_average": Avg(field)
            for name, field in RATING_FIELDS.items()
        }
    )
    return {
        name: (
            round(float(aggregate[f"{name}_average"]), 2)
            if aggregate[f"{name}_average"] is not None
            else None
        )
        for name in RATING_FIELDS
    }


class FarmerReviewCreateView(APIView):
    permission_classes = [IsAuthenticated]
    http_method_names = ["post", "options"]

    def post(self, request):
        customer = _require_profile(request, "customer")
        serializer = FarmerReviewCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                review = serializer.save(customer=customer)
        except IntegrityError:
            return Response(
                {"detail": "You have already reviewed this farmer for this order."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            CustomerSubmittedReviewSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )


class CustomerSubmittedReviewsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        customer = _require_profile(request, "customer")
        reviews = FarmerReview.objects.filter(
            customer=customer,
        ).select_related("farmer__user")
        return Response(
            CustomerSubmittedReviewSerializer(reviews, many=True).data,
        )


class PublicFarmerReviewsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, farmer_id):
        farmer = get_object_or_404(
            UserProfile.objects.filter(
                pk=farmer_id,
                role="farmer",
                is_public_profile=True,
            )
        )
        reviews = FarmerReview.objects.filter(
            farmer=farmer,
            is_visible=True,
        )
        counts = {
            entry["overall_rating"]: entry["count"]
            for entry in reviews.values("overall_rating").annotate(
                count=Count("pk")
            )
        }
        return Response(
            {
                "farmer_id": farmer.pk,
                "total_reviews": reviews.count(),
                "averages": _rating_averages(reviews),
                "rating_distribution": {
                    str(rating): counts.get(rating, 0)
                    for rating in range(1, 6)
                },
                "reviews": PublicFarmerReviewSerializer(
                    reviews.select_related("customer__user")[:50],
                    many=True,
                ).data,
            }
        )


class FarmerReviewDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        farmer = _require_profile(request, "farmer")
        reviews = FarmerReview.objects.filter(
            farmer=farmer,
            is_visible=True,
        )
        counts = {
            entry["overall_rating"]: entry["count"]
            for entry in reviews.values("overall_rating").annotate(
                count=Count("pk")
            )
        }
        return Response(
            {
                "total_reviews": reviews.count(),
                "averages": _rating_averages(reviews),
                "rating_distribution": {
                    str(rating): counts.get(rating, 0)
                    for rating in range(1, 6)
                },
                "reviews": PublicFarmerReviewSerializer(
                    reviews[:20],
                    many=True,
                ).data,
            }
        )


class FarmerReviewReportView(APIView):
    permission_classes = [IsAuthenticated]
    http_method_names = ["post", "options"]

    def post(self, request, pk):
        reporter = _require_profile(request)
        serializer = ReviewReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.validated_data["review"]
        if review.pk != pk or not review.is_visible:
            raise ValidationError(
                {"review": "This review is not available for reporting."}
            )
        try:
            with transaction.atomic():
                report = ReviewReport.objects.create(
                    review=review,
                    reporter=reporter,
                    reason=serializer.validated_data["reason"].strip(),
                )
        except IntegrityError:
            return Response(
                {"detail": "You have already reported this review."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {"id": report.pk, "status": report.status},
            status=status.HTTP_201_CREATED,
        )


class AdminFarmerReviewsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        queryset = FarmerReview.objects.select_related(
            "customer__user",
            "farmer__user",
        ).annotate(report_count=Count("reports", distinct=True))
        visibility = request.query_params.get("is_visible", "").strip()
        if visibility:
            if visibility.lower() not in {"true", "false"}:
                raise ValidationError(
                    {"is_visible": "Use true or false."}
                )
            queryset = queryset.filter(is_visible=visibility.lower() == "true")
        search = request.query_params.get("search", "").strip()
        for term in search.split():
            queryset = queryset.filter(
                Q(comment__icontains=term)
                | Q(farmer__farm_name__icontains=term)
                | Q(farmer__user__username__icontains=term)
                | Q(customer__user__username__icontains=term)
            )
        return Response(
            AdminFarmerReviewSerializer(queryset, many=True).data,
        )


class AdminReviewReportsView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        queryset = ReviewReport.objects.select_related(
            "review__farmer__user",
            "reporter__user",
        )
        report_status = request.query_params.get("status", "").strip()
        if report_status:
            if report_status not in dict(ReviewReport.Status.choices):
                raise ValidationError({"status": "Choose a valid report status."})
            queryset = queryset.filter(status=report_status)
        search = request.query_params.get("search", "").strip()
        for term in search.split():
            queryset = queryset.filter(
                Q(reason__icontains=term)
                | Q(review__comment__icontains=term)
                | Q(review__farmer__user__username__icontains=term)
            )
        return Response(
            AdminReviewReportSerializer(queryset, many=True).data,
        )


class AdminReviewModerationView(APIView):
    permission_classes = [IsAdminUser]
    http_method_names = ["post", "options"]

    @transaction.atomic
    def post(self, request, pk):
        serializer = ReviewModerationInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = get_object_or_404(
            FarmerReview.objects.select_for_update(),
            pk=pk,
        )
        new_visibility = serializer.validated_data["is_visible"]
        if review.is_visible == new_visibility:
            raise ValidationError(
                {"is_visible": "The review already has this visibility."}
            )

        old_visibility = review.is_visible
        review.is_visible = new_visibility
        review.save(update_fields=["is_visible", "updated_at"])
        ReviewModerationAudit.objects.create(
            review=review,
            actor=request.user,
            previous_visibility=old_visibility,
            new_visibility=new_visibility,
            reason=serializer.validated_data["reason"],
        )
        if not new_visibility:
            review.reports.filter(status=ReviewReport.Status.PENDING).update(
                status=ReviewReport.Status.RESOLVED,
            )
        return Response(AdminFarmerReviewSerializer(review).data)


class AdminReviewModerationHistoryView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        history = ReviewModerationAudit.objects.select_related(
            "actor",
            "review",
        )
        return Response(
            ReviewModerationAuditSerializer(history, many=True).data,
        )
