import mimetypes
from pathlib import Path

from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from .models import FPO, FPOJoinRequest
from .pagination import FPOPagination
from .permissions import IsFarmer
from .serializers import (
    FPOJoinRequestCreateSerializer,
    FPOJoinRequestReviewListSerializer,
    FPOJoinRequestReviewSerializer,
    FPOJoinRequestStatusSerializer,
    FPORegistrationReviewSerializer,
    FPORegistrationSerializer,
    PublicFPOSerializer,
)


class PublicFPOListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicFPOSerializer
    pagination_class = FPOPagination

    def get_queryset(self):
        queryset = FPO.objects.filter(status=FPO.Status.APPROVED)
        for field in ("district", "taluk"):
            value = self.request.query_params.get(field)
            if value:
                queryset = queryset.filter(**{f"{field}__iexact": value.strip()})
        crop = self.request.query_params.get("crop")
        if crop:
            queryset = queryset.filter(main_crops__contains=[crop.strip()])
        return queryset.order_by("name", "pk")


class PublicFPODetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicFPOSerializer
    queryset = FPO.objects.filter(status=FPO.Status.APPROVED)


class FarmerFPORegistrationListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsFarmer]
    serializer_class = FPORegistrationSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = FPOPagination

    def get_queryset(self):
        return FPO.objects.filter(
            submitted_by=self.request.user.profile,
        ).select_related("submitted_by__user", "reviewed_by")


class FarmerFPOJoinRequestListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsFarmer]
    serializer_class = FPOJoinRequestStatusSerializer
    pagination_class = FPOPagination

    def get_queryset(self):
        return FPOJoinRequest.objects.filter(
            farmer=self.request.user.profile,
        ).select_related("fpo", "reviewed_by")


class FPOJoinRequestListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, FormParser]
    pagination_class = FPOPagination

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsFarmer()]
        return [IsAuthenticated()]

    def get_fpo(self):
        if not hasattr(self, "_fpo"):
            self._fpo = get_object_or_404(FPO, pk=self.kwargs["fpo_id"])
        return self._fpo

    def get_queryset(self):
        fpo = self.get_fpo()
        user = self.request.user
        profile = getattr(user, "profile", None)
        is_authorised_account = (
            fpo.status == FPO.Status.APPROVED
            and profile is not None
            and profile.pk == fpo.submitted_by_id
        )
        if not user.is_staff and not is_authorised_account:
            raise PermissionDenied(
                "Only the FPO authorised account or a staff user can view these requests."
            )
        return (
            FPOJoinRequest.objects.filter(fpo=fpo)
            .select_related("fpo", "farmer__user", "reviewed_by")
            .order_by("-created_at", "-pk")
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return FPOJoinRequestCreateSerializer
        return FPOJoinRequestReviewListSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.method == "POST":
            context["fpo"] = self.get_fpo()
        return context

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError as error:
            raise ValidationError(
                {"detail": "A pending join request already exists."}
            ) from error


class AdminFPOJoinRequestListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAdminUser]
    serializer_class = FPOJoinRequestReviewListSerializer
    pagination_class = FPOPagination

    def get_queryset(self):
        queryset = FPOJoinRequest.objects.select_related(
            "fpo",
            "farmer__user",
            "reviewed_by",
        )
        requested_status = self.request.query_params.get(
            "status",
            FPOJoinRequest.Status.PENDING,
        )
        if requested_status != "all":
            if requested_status not in FPOJoinRequest.Status.values:
                raise ValidationError({"status": "Unknown join request status."})
            queryset = queryset.filter(status=requested_status)

        fpo_id = self.request.query_params.get("fpo")
        if fpo_id:
            try:
                fpo_id = int(fpo_id)
            except ValueError as error:
                raise ValidationError({"fpo": "Enter a valid FPO ID."}) from error
            queryset = queryset.filter(fpo_id=fpo_id)
        return queryset


class FPORegistrationDocumentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        fpo = get_object_or_404(FPO, pk=pk)
        profile = getattr(request.user, "profile", None)
        if not request.user.is_staff and (
            profile is None or profile.pk != fpo.submitted_by_id
        ):
            raise PermissionDenied(
                "Only the submitting farmer or a staff user can access this document."
            )
        if not fpo.registration_document:
            raise Http404("Registration document not found.")
        storage = fpo.registration_document.storage
        if not storage.exists(fpo.registration_document.name):
            raise Http404("Registration document not found.")

        filename = Path(fpo.registration_document.name).name
        content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        response = FileResponse(
            fpo.registration_document.open("rb"),
            content_type=content_type,
            as_attachment=True,
            filename=filename,
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response


class AdminFPORegistrationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAdminUser]
    serializer_class = FPORegistrationSerializer
    pagination_class = FPOPagination

    def get_queryset(self):
        queryset = FPO.objects.select_related(
            "submitted_by__user",
            "reviewed_by",
        )
        requested_status = self.request.query_params.get("status", FPO.Status.PENDING)
        if requested_status == "all":
            return queryset
        if requested_status not in FPO.Status.values:
            raise ValidationError({"status": "Unknown FPO registration status."})
        return queryset.filter(status=requested_status)


class AdminFPORegistrationReviewView(APIView):
    permission_classes = [IsAuthenticated, IsAdminUser]

    def post(self, request, pk):
        with transaction.atomic():
            fpo = get_object_or_404(
                FPO.objects.select_for_update(),
                pk=pk,
            )
            serializer = FPORegistrationReviewSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            if fpo.status != FPO.Status.PENDING:
                raise ValidationError(
                    {"status": "Only pending FPO registrations can be reviewed."}
                )
            fpo.status = serializer.validated_data["action"]
            fpo.admin_review_remarks = serializer.validated_data.get("remarks", "")
            fpo.reviewed_by = request.user
            fpo.reviewed_at = timezone.now()
            fpo.save(
                update_fields=[
                    "status",
                    "admin_review_remarks",
                    "reviewed_by",
                    "reviewed_at",
                    "updated_at",
                ]
            )
        return Response(
            FPORegistrationSerializer(
                fpo,
                context={"request": request},
            ).data,
            status=status.HTTP_200_OK,
        )


class FPOJoinRequestReviewView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        with transaction.atomic():
            join_request = get_object_or_404(
                FPOJoinRequest.objects.select_for_update().select_related("fpo"),
                pk=pk,
            )
            profile = getattr(request.user, "profile", None)
            is_authorised_account = (
                join_request.fpo.status == FPO.Status.APPROVED
                and profile is not None
                and profile.pk == join_request.fpo.submitted_by_id
            )
            if not request.user.is_staff and not is_authorised_account:
                raise PermissionDenied(
                    "Only the FPO authorised account or a staff user can review requests."
                )

            serializer = FPOJoinRequestReviewSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            if join_request.status != FPOJoinRequest.Status.PENDING:
                raise ValidationError(
                    {"status": "Only pending join requests can be reviewed."}
                )
            join_request.status = serializer.validated_data["action"]
            join_request.review_remarks = serializer.validated_data.get("remarks", "")
            join_request.reviewed_by = request.user
            join_request.save(
                update_fields=[
                    "status",
                    "review_remarks",
                    "reviewed_by",
                    "updated_at",
                ]
            )
        return Response(
            FPOJoinRequestReviewListSerializer(
                join_request,
                context={"request": request},
            ).data,
            status=status.HTTP_200_OK,
        )
