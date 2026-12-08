import mimetypes

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    FarmerVerificationAudit,
    FarmerVerificationDocument,
    UserProfile,
)
from .serializers import ProfileSerializer
from .verification_serializers import (
    AdminFarmerVerificationSerializer,
    FarmerVerificationAuditSerializer,
    FarmerVerificationDecisionSerializer,
    FarmerVerificationDocumentSerializer,
    FarmerVerificationDocumentUploadSerializer,
)


STATUS_EXPLANATIONS = {
    UserProfile.VerificationStatus.PENDING: (
        "Your details are waiting for an administrator to review them."
    ),
    UserProfile.VerificationStatus.APPROVED: (
        "An administrator has approved your farmer verification."
    ),
    UserProfile.VerificationStatus.REJECTED: (
        "Your verification was not approved. Review the administrator's reason."
    ),
    UserProfile.VerificationStatus.MORE_INFO_REQUIRED: (
        "An administrator needs more information. Update your farm details or "
        "submit replacement documents, then wait for review."
    ),
    UserProfile.VerificationStatus.SUSPENDED: (
        "Your verification is suspended while an administrator reviews it."
    ),
}

ALLOWED_STATUS_TRANSITIONS = {
    UserProfile.VerificationStatus.PENDING: {
        UserProfile.VerificationStatus.APPROVED,
        UserProfile.VerificationStatus.REJECTED,
        UserProfile.VerificationStatus.MORE_INFO_REQUIRED,
    },
    UserProfile.VerificationStatus.MORE_INFO_REQUIRED: {
        UserProfile.VerificationStatus.APPROVED,
        UserProfile.VerificationStatus.REJECTED,
        UserProfile.VerificationStatus.MORE_INFO_REQUIRED,
    },
    UserProfile.VerificationStatus.REJECTED: {
        UserProfile.VerificationStatus.PENDING,
    },
    UserProfile.VerificationStatus.APPROVED: {
        UserProfile.VerificationStatus.SUSPENDED,
    },
    UserProfile.VerificationStatus.SUSPENDED: {
        UserProfile.VerificationStatus.APPROVED,
    },
}


def _require_farmer(request):
    profile = getattr(request.user, "profile", None)
    if profile is None or profile.role != "farmer":
        raise PermissionDenied("Only farmers can access verification details.")
    return profile


class FarmerVerificationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        farmer = _require_farmer(request)
        latest_audit = farmer.verification_history.first()
        return Response(
            {
                "status": farmer.verification_status,
                "explanation": STATUS_EXPLANATIONS[farmer.verification_status],
                "latest_reason": latest_audit.reason if latest_audit else "",
                "profile": ProfileSerializer(
                    farmer,
                    context={"request": request},
                ).data,
                "documents": FarmerVerificationDocumentSerializer(
                    farmer.verification_documents.all(),
                    many=True,
                ).data,
                "history": FarmerVerificationAuditSerializer(
                    farmer.verification_history.all(),
                    many=True,
                ).data,
            }
        )


class FarmerVerificationDocumentUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        farmer = _require_farmer(request)
        serializer = FarmerVerificationDocumentUploadSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        document = serializer.save()
        return Response(
            FarmerVerificationDocumentSerializer(document).data,
            status=status.HTTP_201_CREATED,
        )


class FarmerVerificationDocumentDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        document = get_object_or_404(
            FarmerVerificationDocument.objects.select_related("farmer__user"),
            pk=pk,
        )
        profile = getattr(request.user, "profile", None)
        if not request.user.is_staff and (
            profile is None
            or profile.role != "farmer"
            or profile.pk != document.farmer_id
        ):
            raise PermissionDenied(
                "You are not allowed to access this verification document."
            )

        if not document.file.storage.exists(document.file.name):
            raise Http404("Verification document not found.")
        document.file.open("rb")
        content_type = mimetypes.guess_type(document.original_filename)[0]
        response = FileResponse(
            document.file,
            as_attachment=True,
            filename=document.original_filename,
            content_type=content_type or "application/octet-stream",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class AdminFarmerVerificationListView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        queryset = UserProfile.objects.filter(role="farmer").select_related(
            "user"
        ).prefetch_related(
            "verification_documents",
            "verification_history__actor",
        )
        status_filter = request.query_params.get("status", "").strip()
        valid_statuses = dict(UserProfile.VerificationStatus.choices)
        if status_filter:
            if status_filter not in valid_statuses:
                raise ValidationError({"status": "Choose a valid verification status."})
            queryset = queryset.filter(verification_status=status_filter)

        search = request.query_params.get("search", "").strip()
        for term in search.split():
            queryset = queryset.filter(
                Q(user__first_name__icontains=term)
                | Q(user__last_name__icontains=term)
                | Q(user__username__icontains=term)
                | Q(mobile__icontains=term)
                | Q(farm_name__icontains=term)
                | Q(village__icontains=term)
                | Q(taluk__icontains=term)
                | Q(district__icontains=term)
            )

        counts = {
            entry["verification_status"]: entry["count"]
            for entry in UserProfile.objects.filter(role="farmer")
            .values("verification_status")
            .annotate(count=Count("pk"))
        }
        return Response(
            {
                "counts": {
                    value: counts.get(value, 0)
                    for value in valid_statuses
                },
                "results": AdminFarmerVerificationSerializer(
                    queryset.order_by("created_at", "pk"),
                    many=True,
                ).data,
            }
        )


class AdminFarmerVerificationDetailView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request, pk):
        farmer = get_object_or_404(
            UserProfile.objects.filter(role="farmer")
            .select_related("user")
            .prefetch_related(
                "verification_documents",
                "verification_history__actor",
            ),
            pk=pk,
        )
        return Response(
            AdminFarmerVerificationSerializer(farmer).data,
        )


class AdminFarmerVerificationDecisionView(APIView):
    permission_classes = [IsAdminUser]

    @transaction.atomic
    def post(self, request, pk):
        decision = FarmerVerificationDecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)
        new_status = decision.validated_data["status"]
        reason = decision.validated_data.get("reason", "").strip()
        required_reason_statuses = {
            UserProfile.VerificationStatus.REJECTED,
            UserProfile.VerificationStatus.MORE_INFO_REQUIRED,
            UserProfile.VerificationStatus.SUSPENDED,
        }
        if new_status in required_reason_statuses and not reason:
            raise ValidationError(
                {"reason": "A reason is required for this decision."}
            )

        farmer = get_object_or_404(
            UserProfile.objects.select_for_update().filter(role="farmer"),
            pk=pk,
        )
        previous_status = farmer.verification_status
        if new_status not in ALLOWED_STATUS_TRANSITIONS[previous_status]:
            raise ValidationError(
                {
                    "status": (
                        f"Cannot change verification from {previous_status} "
                        f"to {new_status}."
                    )
                }
            )

        farmer.verification_status = new_status
        farmer.is_verified_farmer = (
            new_status == UserProfile.VerificationStatus.APPROVED
        )
        farmer.save(
            update_fields=["verification_status", "is_verified_farmer"]
        )
        FarmerVerificationAudit.objects.create(
            farmer=farmer,
            actor=request.user,
            previous_status=previous_status,
            new_status=new_status,
            reason=reason,
        )
        FarmerVerificationDocument.objects.filter(
            farmer=farmer,
            status=FarmerVerificationDocument.Status.SUBMITTED,
        ).update(
            status=FarmerVerificationDocument.Status.REVIEWED,
            reviewed_at=timezone.now(),
            reviewed_by=request.user,
        )
        return Response(
            AdminFarmerVerificationSerializer(
                farmer,
                context={"request": request},
            ).data
        )
