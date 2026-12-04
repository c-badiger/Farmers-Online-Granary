import re
from datetime import date
from urllib.parse import urlparse

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .knowledge import (
    canonical_crop,
    crops_in_text,
    is_farming_question,
    retrieve_knowledge,
)
from .ollama import (
    OllamaResponseError,
    OllamaTimeoutError,
    OllamaUnavailableError,
    generate_answer,
)
from .permissions import IsFarmer
from .serializers import FarmingAssistantChatSerializer


PESTICIDE_TERMS = (
    "pesticide",
    "insecticide",
    "fungicide",
    "herbicide",
    "chemical",
    "spray",
    "dose",
    "ಕೀಟನಾಶಕ",
    "ಸಿಂಪಡಣೆ",
    "ಔಷಧಿ",
    "ರಾಸಾಯನಿಕ",
    "ವಿಷ",
)

DISEASE_TERMS = (
    "disease",
    "symptom",
    "infection",
    "pest",
    "insect",
    "leaf",
    "leaves",
    "yellow",
    "wilt",
    "rot",
    "spots",
    "ಕೀಟ",
    "ರೋಗ",
    "ಎಲೆ",
    "ಕಲೆ",
    "ಹಳದಿ",
    "ಒಣಗ",
    "ಶಿಲೀಂಧ್ರ",
)

FERTILISER_TERMS = (
    "fertilizer",
    "fertiliser",
    "nutrient",
    "ಗೊಬ್ಬರ",
    "ರಸಗೊಬ್ಬರ",
    "ಪೋಷಕಾಂಶ",
)

# No current Ragi or Tomato fertilizer recommendation has verified evidence.
TRUSTED_FERTILISER_EVIDENCE = ()
TRUSTED_EVIDENCE_FIELDS = (
    "crop",
    "source_organization",
    "source_title",
    "source_url",
    "source_section",
    "claim",
    "reviewed_on",
)


def _safety_warning(data):
    text = " ".join(
        value
        for value in (
            data["question"],
            data.get("crop", ""),
            data.get("symptoms", ""),
        )
        if value
    ).casefold()

    if any(term in text for term in PESTICIDE_TERMS):
        if data["language"] == "kn":
            return (
                "ಈ AI ಉತ್ತರದ ಆಧಾರದ ಮೇಲೆ ಮಾತ್ರ ಕೀಟನಾಶಕವನ್ನು ಬಳಸಬೇಡಿ ಅಥವಾ "
                "ಮಿಶ್ರಣ ಮಾಡಬೇಡಿ. ಉತ್ಪನ್ನದ ಲೇಬಲ್ ಪರಿಶೀಲಿಸಿ; ಬೆಳೆಗೆ ಸರಿಯಾದ "
                "ರೋಗನಿರ್ಣಯ ಮತ್ತು ಬಳಕೆಗಾಗಿ ಸ್ಥಳೀಯ ಕೃಷಿ ತಜ್ಞರನ್ನು ಸಂಪರ್ಕಿಸಿ."
            )
        return (
            "Do not apply or mix a pesticide based only on this AI response. "
            "Check the product label and contact a local agricultural "
            "professional for crop-specific diagnosis and use."
        )

    if any(term in text for term in DISEASE_TERMS):
        if data["language"] == "kn":
            return (
                "ಸಂಪೂರ್ಣ ಲಕ್ಷಣಗಳು ಮತ್ತು ಬೆಳೆಯ ವಿವರಗಳಿಲ್ಲದೆ ರೋಗನಿರ್ಣಯ "
                "ಮಾಡುವುದು ಅಥವಾ ರಾಸಾಯನಿಕ ಚಿಕಿತ್ಸೆ ಸೂಚಿಸುವುದು ಸುರಕ್ಷಿತವಲ್ಲ."
            )
        return (
            "It is not safe to diagnose or recommend chemical treatment "
            "without complete symptom and crop details."
        )

    return ""


def _requested_crop(data):
    crops_in_question = crops_in_text(data.get("question", ""))
    explicit_crop = data.get("crop", "")
    if explicit_crop:
        canonical_explicit_crop = canonical_crop(explicit_crop)
        if (
            not canonical_explicit_crop
            or crops_in_question - {canonical_explicit_crop}
        ):
            return ""
        return canonical_explicit_crop

    return next(iter(crops_in_question)) if len(crops_in_question) == 1 else ""


def _direct_intent_response(data):
    question = data["question"].casefold().strip()
    language = data["language"]
    greeting = re.sub(r"[!?,.;:]+$", "", question).strip()
    if greeting in {
        "hi",
        "hello",
        "hey",
        "hi there",
        "hello there",
        "hey there",
        "good morning",
        "good afternoon",
        "good evening",
        "ನಮಸ್ಕಾರ",
        "ನಮಸ್ತೆ",
        "ಹಲೋ",
        "ಹಾಯ್",
    }:
        answer = (
            "ನಮಸ್ಕಾರ! ಕೃಷಿ ವಿಷಯಗಳಲ್ಲಿ ನಾನು ಸಹಾಯ ಮಾಡಬಹುದು. ಏನು ತಿಳಿಯಲು ಬಯಸುತ್ತೀರಿ?"
            if language == "kn"
            else "Hi! I can help with farming questions. What would you like to know?"
        )
        return {
            "answer": answer,
            "information_type": "general_ai_guidance",
            "follow_up_questions": [],
        }

    asks_capabilities = re.search(
        r"\bwhat can you do\b|\bwhat can you help(?: me)? with\b|"
        r"\bhow can you help(?: me)?\b|\bwhat can i ask\b",
        question,
    ) or any(
        phrase in question
        for phrase in ("ನೀವು ಏನು ಮಾಡಬಹುದು", "ನೀವು ಹೇಗೆ ಸಹಾಯ", "ಯಾವ ವಿಷಯಗಳಲ್ಲಿ ಸಹಾಯ")
    )
    if asks_capabilities:
        answer = (
            "ಬೆಳೆ ಬೆಳವಣಿಗೆ, ಮಣ್ಣು, ನೀರಾವರಿ, ಸಾಮಾನ್ಯ ಕೀಟ ಮತ್ತು ರೋಗಗಳ ಬಗ್ಗೆ "
            "ಸಹಾಯ ಮಾಡಬಹುದು. ಗೊಬ್ಬರ ಅಥವಾ ಕೀಟನಾಶಕದ ಬಳಕೆಗೆ ಪರಿಶೀಲಿತ ಮಾಹಿತಿ "
            "ಮತ್ತು ಸುರಕ್ಷತಾ ಮಾರ್ಗದರ್ಶನವನ್ನೇ ನೀಡುತ್ತೇನೆ."
            if language == "kn"
            else "I can help with crop cultivation, soil, irrigation, common "
            "pests and diseases, and general farm guidance. For fertilizer "
            "or pesticide use, I stick to verified information and safety guidance."
        )
        return {
            "answer": answer,
            "information_type": "general_ai_guidance",
            "follow_up_questions": [],
        }

    if not is_farming_question(data["question"]):
        answer = (
            "ನಾನು ಕೃಷಿ ಸಹಾಯಕ; ಬೆಳೆ, ಮಣ್ಣು, ನೀರಾವರಿ, ಕೀಟ, ರೋಗ ಮತ್ತು ಸಾಮಾನ್ಯ "
            "ಕೃಷಿ ವಿಷಯಗಳಲ್ಲಿ ಸಹಾಯ ಮಾಡುತ್ತೇನೆ. ದಯವಿಟ್ಟು ಕೃಷಿ ಪ್ರಶ್ನೆಯನ್ನು ಕೇಳಿ."
            if language == "kn"
            else "I’m a farming assistant and can help with crops, cultivation, "
            "soil, irrigation, pests, diseases, and general farm guidance. "
            "Please ask me a farming question."
        )
        return {
            "answer": answer,
            "information_type": "general_ai_guidance",
            "follow_up_questions": [],
        }

    return None


def _record_is_complete(record):
    if not isinstance(record, dict):
        return False

    if not all(
        isinstance(record.get(field), str) and record[field].strip()
        for field in TRUSTED_EVIDENCE_FIELDS
        + ("content_en", "content_kn")
    ):
        return False

    if canonical_crop(record["crop"]) != record["crop"]:
        return False

    try:
        reviewed_on = date.fromisoformat(record["reviewed_on"]).isoformat()
        if reviewed_on != record["reviewed_on"]:
            return False
    except ValueError:
        return False

    parsed_url = urlparse(record["source_url"])
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        return False

    return True


def _has_trusted_fertiliser_evidence(entry, data):
    if not isinstance(entry, dict) or entry.get("topic") != "nutrient_management":
        return False

    requested_crop = _requested_crop(data)
    if not requested_crop or canonical_crop(entry.get("crop", "")) != requested_crop:
        return False

    language = data.get("language")
    if language not in {"en", "kn"}:
        return False

    evidence = entry.get("fertiliser_evidence")
    source = entry.get("source")
    if not isinstance(evidence, dict) or not isinstance(source, dict):
        return False

    for record in TRUSTED_FERTILISER_EVIDENCE:
        if not _record_is_complete(record) or record["crop"] != requested_crop:
            continue
        if any(
            evidence.get(field) != record[field]
            for field in TRUSTED_EVIDENCE_FIELDS
        ):
            continue
        if any(
            source.get(entry_field) != record[record_field]
            for entry_field, record_field in (
                ("organization", "source_organization"),
                ("title", "source_title"),
                ("url", "source_url"),
                ("reviewed_on", "reviewed_on"),
            )
        ):
            continue
        if entry.get("content") != record[f"content_{language}"]:
            continue
        return True

    return False


def _asks_for_fertiliser(data):
    text = " ".join(
        value
        for value in (data["question"], data.get("crop", ""))
        if value
    ).casefold()
    return any(term in text for term in FERTILISER_TERMS)


def _needs_fertiliser_fallback(data, knowledge_entries):
    if not _asks_for_fertiliser(data):
        return False

    return not any(
        _has_trusted_fertiliser_evidence(entry, data)
        for entry in knowledge_entries
    )


def _fertiliser_safety_response(language):
    if language == "kn":
        return {
            "answer": (
                "ನೀವು ಕೇಳಿದ ಗೊಬ್ಬರದ ಬಗ್ಗೆ ನಿಖರವಾದ ಮಾಹಿತಿ ನೀಡಲು ಈಗ ನನಗೆ "
                "ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ. ತಪ್ಪು ಮಾಹಿತಿ ನೀಡಬಾರದು ಎಂಬ ಕಾರಣದಿಂದ "
                "ಗೊಬ್ಬರದ ಹೆಸರು, ಪ್ರಮಾಣ ಮತ್ತು ಹಾಕುವ ಸಮಯವನ್ನು ಊಹಿಸಿ "
                "ಹೇಳುವುದಿಲ್ಲ.\n\n"
                "ನಿಮ್ಮ ಮಣ್ಣಿನ ಪರೀಕ್ಷೆಯ ವರದಿಯನ್ನು ಪರಿಶೀಲಿಸಿ ಅಥವಾ ಹತ್ತಿರದ "
                "ಕೃಷಿ ಇಲಾಖೆಯ ಅಧಿಕಾರಿಯನ್ನು ಸಂಪರ್ಕಿಸಿ. ನಿಮ್ಮ ಮಣ್ಣಿನ "
                "ಪರೀಕ್ಷೆಯ ವರದಿಯನ್ನು ಇಲ್ಲಿ ಹಂಚಿಕೊಂಡರೆ, ಅದರಲ್ಲಿರುವ "
                "ಮಾಹಿತಿಯನ್ನು ಸರಳ ಕನ್ನಡದಲ್ಲಿ ಅರ್ಥಮಾಡಿಕೊಳ್ಳಲು ನಾನು "
                "ಸಹಾಯ ಮಾಡುತ್ತೇನೆ."
            ),
            "information_type": "general_ai_guidance",
            "follow_up_questions": [
                "ನಿಮ್ಮ ಮಣ್ಣಿನ ಪರೀಕ್ಷೆಯ ವರದಿ ಇದೆಯೇ?",
                "ನಿಮ್ಮ ತಾಲ್ಲೂಕು ಯಾವುದು?",
            ],
        }

    return {
        "answer": (
            "A verified, current fertilizer recommendation is not available "
            "for your crop. I will not guess the fertilizer type, quantity, "
            "or application timing. Please consult your soil-test report and "
            "your local Agriculture Department or Krishi Vigyan Kendra (KVK) "
            "for current advice. You can share your soil-test report here, "
            "and I can help explain it."
        ),
        "information_type": "general_ai_guidance",
        "follow_up_questions": [
            "Would you like to share your soil-test report?",
        ],
    }


def _fertiliser_fallback_sources(entries, data):
    requested_crop = _requested_crop(data)
    if not requested_crop:
        return []

    return [
        entry
        for entry in entries
        if entry.get("topic") == "nutrient_management"
        and canonical_crop(entry.get("crop", "")) == requested_crop
    ]


def _enforce_information_type(generated, data, knowledge_entries):
    if generated["information_type"] != "source_supported":
        return

    if not knowledge_entries:
        generated["information_type"] = "general_ai_guidance"
        return

    asks_fertiliser = _asks_for_fertiliser(data)
    has_verified_fertiliser_advice = any(
        _has_trusted_fertiliser_evidence(entry, data)
        for entry in knowledge_entries
    )
    has_insufficient_evidence = any(
        entry.get("evidence_status") == "insufficient"
        for entry in knowledge_entries
    )
    if (
        (asks_fertiliser and not has_verified_fertiliser_advice)
        or has_insufficient_evidence
    ):
        generated["information_type"] = "general_ai_guidance"


def _sources_for(entries):
    return [
        {
            "id": entry["id"],
            **entry["source"],
        }
        for entry in entries
    ]


class FarmingAssistantChatView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    def post(self, request):
        serializer = FarmingAssistantChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        direct_response = _direct_intent_response(data)
        if direct_response:
            return Response(
                {
                    **direct_response,
                    "language": data["language"],
                    "sources": [],
                    "safety_warning": _safety_warning(data),
                },
                status=status.HTTP_200_OK,
            )

        try:
            knowledge_entries = retrieve_knowledge(
                question=data["question"],
                language=data["language"],
                crop=data.get("crop", ""),
                district=data.get("district", ""),
                location=data.get("location", ""),
                symptoms=data.get("symptoms", ""),
            )
            response_sources = knowledge_entries
            if _needs_fertiliser_fallback(data, knowledge_entries):
                generated = _fertiliser_safety_response(data["language"])
                response_sources = _fertiliser_fallback_sources(
                    knowledge_entries,
                    data,
                )
            else:
                generated = generate_answer(data, knowledge_entries)
        except OllamaTimeoutError:
            return Response(
                {"detail": "The local AI model timed out. Please try again."},
                status=status.HTTP_504_GATEWAY_TIMEOUT,
            )
        except OllamaUnavailableError:
            return Response(
                {
                    "detail": (
                        "The local AI model is unavailable. Check that Ollama "
                        "is running and the configured model is installed."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except OllamaResponseError:
            return Response(
                {
                    "detail": (
                        "The local AI model returned an invalid response. "
                        "Please try again."
                    )
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if not knowledge_entries:
            generated["information_type"] = "general_ai_guidance"
            if not generated["follow_up_questions"]:
                generated["follow_up_questions"] = (
                    [
                        "ಯಾವ ಬೆಳೆ ಅಥವಾ ಕೃಷಿ ವಿಷಯದ ಬಗ್ಗೆ ಕೇಳುತ್ತಿದ್ದೀರಿ?",
                        "ನಿಮ್ಮ ಜಮೀನು ಯಾವ ಜಿಲ್ಲೆ ಅಥವಾ ಸ್ಥಳದಲ್ಲಿದೆ?",
                    ]
                    if data["language"] == "kn"
                    else [
                        "Which crop or farming topic are you asking about?",
                        "Which district or location is the farm in?",
                    ]
                )

        _enforce_information_type(generated, data, knowledge_entries)

        return Response(
            {
                **generated,
                "language": data["language"],
                "sources": _sources_for(response_sources),
                "safety_warning": _safety_warning(data),
            },
            status=status.HTTP_200_OK,
        )
