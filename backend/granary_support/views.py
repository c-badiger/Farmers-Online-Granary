from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .ollama_service import (
    OllamaInvalidResponse,
    OllamaModelMissing,
    OllamaTimeout,
    OllamaUnavailable,
    answer_support_question,
)
from .serializers import SupportQuestionSerializer
from .throttles import (
    GranarySupportAnonymousThrottle,
    GranarySupportAuthenticatedThrottle,
)


class GranarySupportQuestionView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [
        GranarySupportAnonymousThrottle,
        GranarySupportAuthenticatedThrottle,
    ]

    def post(self, request):
        serializer = SupportQuestionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            result = answer_support_question(**serializer.validated_data)
        except OllamaTimeout:
            return Response(
                {"code": "ollama_timeout"},
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )
        except OllamaModelMissing:
            return Response(
                {"code": "ollama_model_missing"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except OllamaUnavailable:
            return Response(
                {"code": "ollama_unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except OllamaInvalidResponse:
            return Response(
                {"code": "ollama_invalid_response"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(result, status=status.HTTP_200_OK)
