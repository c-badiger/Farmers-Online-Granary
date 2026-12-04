import json
from unittest.mock import Mock, patch

import requests
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from accounts.models import UserProfile
from .knowledge import retrieve_knowledge
from .ollama import OllamaUnavailableError, generate_answer
from .views import (
    _has_trusted_fertiliser_evidence,
    _needs_fertiliser_fallback,
)


class FarmingAssistantChatTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.farmer = user_model.objects.create_user(
            username="assistant-farmer",
            password="test-password",
        )
        UserProfile.objects.create(
            user=self.farmer,
            role="farmer",
            mobile="8888888881",
        )
        self.customer = user_model.objects.create_user(
            username="assistant-customer",
            password="test-password",
        )
        UserProfile.objects.create(
            user=self.customer,
            role="customer",
            mobile="8888888882",
        )
        self.farmer_token = Token.objects.create(user=self.farmer)
        self.customer_token = Token.objects.create(user=self.customer)
        self.client = APIClient()
        self.url = reverse("chat")

    def authenticate(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    @staticmethod
    def ollama_response(content):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "message": {"content": json.dumps(content, ensure_ascii=False)}
        }
        return response

    @staticmethod
    def ollama_raw_response(content):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"message": {"content": content}}
        return response

    @staticmethod
    def test_only_fertiliser_record(crop="tomato"):
        return {
            "crop": crop,
            "source_organization": "Test-only organization; not a real source",
            "source_title": "Test-only document; not a real source",
            "source_url": "https://fixture.test/fertiliser-document",
            "source_section": "Test-only section; not a real locator",
            "claim": "Test-only fertilizer claim; not agricultural advice.",
            "reviewed_on": "2026-12-04",
            "content_en": "Test-only evidence fixture; not agricultural advice.",
            "content_kn": "ಪರೀಕ್ಷಾ ಸಾಕ್ಷ್ಯ ಮಾದರಿ; ಕೃಷಿ ಸಲಹೆಯಲ್ಲ.",
        }

    @staticmethod
    def entry_from_test_record(record):
        return {
            "id": "test-only-nutrient-entry",
            "crop": record["crop"],
            "topic": "nutrient_management",
            "language": "kn",
            "content": record["content_kn"],
            "source": {
                "organization": record["source_organization"],
                "title": record["source_title"],
                "url": record["source_url"],
                "reviewed_on": record["reviewed_on"],
            },
            "fertiliser_evidence": {
                field: record[field]
                for field in (
                    "crop",
                    "source_organization",
                    "source_title",
                    "source_url",
                    "source_section",
                    "claim",
                    "reviewed_on",
                )
            },
        }

    def test_requires_authenticated_farmer_account(self):
        response = self.client.post(
            self.url,
            {"question": "How do I grow ragi?", "language": "en"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

        self.authenticate(self.customer_token)
        response = self.client.post(
            self.url,
            {"question": "How do I grow ragi?", "language": "en"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_hi_returns_a_brief_greeting_without_crop_guidance(self):
        self.authenticate(self.farmer_token)
        payload = {
            "question": "Hi",
            "language": "en",
            "crop": "ragi",
            "district": "Mysuru",
        }

        with patch("farming_assistant.views.retrieve_knowledge") as retrieve:
            with patch("farming_assistant.views.generate_answer") as generate:
                response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Hi!", response.data["answer"])
        self.assertEqual(response.data["sources"], [])
        self.assertNotIn("Ragi", response.data["answer"])
        retrieve.assert_not_called()
        generate.assert_not_called()
        self.assertEqual(retrieve_knowledge("Hi", "en", crop="ragi"), [])

    def test_hello_with_profile_crop_has_no_ragi_references(self):
        self.authenticate(self.farmer_token)
        response = self.client.post(
            self.url,
            {"question": "Hello", "language": "en", "crop": "ragi"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Hi!", response.data["answer"])
        self.assertEqual(response.data["sources"], [])

    def test_capability_question_describes_farming_assistant(self):
        self.authenticate(self.farmer_token)
        response = self.client.post(
            self.url,
            {"question": "What can you do?", "language": "en", "crop": "ragi"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("crop cultivation", response.data["answer"])
        self.assertIn("pests and diseases", response.data["answer"])
        self.assertEqual(response.data["sources"], [])

    def test_kannada_greeting_uses_selected_language(self):
        self.authenticate(self.farmer_token)
        response = self.client.post(
            self.url,
            {"question": "ಹಾಯ್", "language": "kn", "crop": "ragi"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["language"], "kn")
        self.assertIn("ನಮಸ್ಕಾರ", response.data["answer"])
        self.assertNotIn("Hi!", response.data["answer"])
        self.assertEqual(response.data["sources"], [])

    @patch("farming_assistant.ollama.requests.post")
    def test_ragi_cultivation_returns_only_ragi_references(self, post):
        post.return_value = self.ollama_response(
            {
                "answer": "Ragi is a millet crop.",
                "information_type": "source_supported",
                "follow_up_questions": [],
            }
        )
        self.authenticate(self.farmer_token)
        response = self.client.post(
            self.url,
            {"question": "Tell me about ragi cultivation.", "language": "en"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [source["id"] for source in response.data["sources"]],
            ["ragi-introduction"],
        )

    @patch("farming_assistant.ollama.requests.post")
    def test_tomato_disease_question_returns_tomato_disease_reference(self, post):
        post.return_value = self.ollama_response(
            {
                "answer": (
                    "Tomato can be affected by diseases such as early blight. "
                    "Share the symptoms for more relevant guidance."
                ),
                "information_type": "source_supported",
                "follow_up_questions": ["What symptoms do you see?"],
            }
        )
        self.authenticate(self.farmer_token)
        response = self.client.post(
            self.url,
            {"question": "What diseases affect tomato?", "language": "en"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [source["id"] for source in response.data["sources"]],
            ["tomato-pests-diseases"],
        )

    def test_unrelated_question_gets_no_agricultural_references(self):
        self.authenticate(self.farmer_token)
        for question in (
            "Who won the football match?",
            "What is the water cycle?",
        ):
            with self.subTest(question=question):
                response = self.client.post(
                    self.url,
                    {
                        "question": question,
                        "language": "en",
                        "crop": "ragi",
                    },
                    format="json",
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn("farming assistant", response.data["answer"])
                self.assertEqual(response.data["sources"], [])
                self.assertEqual(
                    retrieve_knowledge(question, "en", crop="ragi"),
                    [],
                )

    @patch("farming_assistant.ollama.requests.post")
    def test_returns_grounded_structured_answer_and_safety_warning(self, post):
        post.return_value = self.ollama_response(
            {
                "answer": "Check the crop-specific IPM package before acting.",
                "information_type": "source_supported",
                "follow_up_questions": ["Which crop is affected?"],
            }
        )
        self.authenticate(self.farmer_token)

        response = self.client.post(
            self.url,
            {
                "question": "Which pesticide should I spray for a pest?",
                "language": "en",
                "crop": "tomato",
                "district": "Mysuru",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["language"], "en")
        self.assertEqual(response.data["information_type"], "source_supported")
        self.assertEqual(response.data["sources"][0]["id"], "tomato-pests-diseases")
        self.assertEqual(
            response.data["sources"][0]["reviewed_on"],
            "2026-12-04",
        )
        self.assertTrue(response.data["safety_warning"])
        self.assertEqual(
            response.data["follow_up_questions"],
            ["Which crop is affected?"],
        )
        self.assertEqual(
            post.call_args.kwargs["json"]["model"],
            "llama3.2:1b",
        )

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_chat_answer_survives_missing_optional_metadata(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "message": {
                "role": "assistant",
                "content": json.dumps(
                    {"answer": "General guidance from the model."}
                ),
            }
        }
        post.return_value = response

        result = generate_answer(
            {"question": "How do I grow ragi?", "language": "en"},
            [],
        )

        self.assertEqual(result["answer"], "General guidance from the model.")
        self.assertEqual(result["information_type"], "general_ai_guidance")
        self.assertEqual(result["follow_up_questions"], [])

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_plain_text_chat_content_is_general_guidance(self, post):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "message": {
                "role": "assistant",
                "content": "Consider soil testing before changing fertiliser.",
            }
        }
        post.return_value = response

        result = generate_answer(
            {"question": "How can I improve soil?", "language": "en"},
            [],
        )

        self.assertEqual(
            result["answer"],
            "Consider soil testing before changing fertiliser.",
        )
        self.assertEqual(result["information_type"], "general_ai_guidance")
        self.assertEqual(result["follow_up_questions"], [])

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_accepts_kannada_plain_text_chat_content(self, post):
        answer = "ಮಣ್ಣಿನ ಪರೀಕ್ಷೆ ಮಾಡಿಸಿ, ನಂತರ ಸ್ಥಳೀಯ ಕೃಷಿ ತಜ್ಞರ ಸಲಹೆ ಪಡೆಯಿರಿ."
        post.return_value = self.ollama_raw_response(answer)

        result = generate_answer(
            {"question": "ಮಣ್ಣಿನ ಫಲವತ್ತತೆಯನ್ನು ಹೇಗೆ ಸುಧಾರಿಸಬಹುದು?", "language": "kn"},
            [],
        )

        self.assertEqual(result["answer"], answer)
        self.assertEqual(result["information_type"], "general_ai_guidance")
        self.assertEqual(result["follow_up_questions"], [])

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_recovers_kannada_answer_from_malformed_json(self, post):
        answer = "ರಾಗಿ ಬೆಳೆ ಬೆಳೆಯಲು ಮಣ್ಣಿನ ತೇವಾಂಶವನ್ನು ಗಮನಿಸಿ."
        post.return_value = self.ollama_raw_response(
            '{"answer": "' + answer
        )

        result = generate_answer(
            {"question": "ರಾಗಿ ಬೆಳೆ ಹೇಗೆ ಬೆಳೆಯಬೇಕು?", "language": "kn"},
            [],
        )

        self.assertEqual(result["answer"], answer)
        self.assertEqual(result["information_type"], "general_ai_guidance")
        self.assertEqual(result["follow_up_questions"], [])

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_ignores_malformed_optional_metadata_when_answer_is_valid(self, post):
        answer = "ಮಣ್ಣಿನ ಪರೀಕ್ಷೆ ಮಾಡಿಸಿ."
        post.return_value = self.ollama_raw_response(
            '{"answer": "' + answer + '", "information_type": invalid'
        )

        result = generate_answer(
            {"question": "ಮಣ್ಣಿನ ಫಲವತ್ತತೆಯನ್ನು ಹೇಗೆ ಸುಧಾರಿಸಬಹುದು?", "language": "kn"},
            [],
        )

        self.assertEqual(result["answer"], answer)
        self.assertEqual(result["information_type"], "general_ai_guidance")
        self.assertEqual(result["follow_up_questions"], [])

    def test_rejects_invalid_language(self):
        self.authenticate(self.farmer_token)
        response = self.client.post(
            self.url,
            {"question": "Hello", "language": "fr"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("language", response.data)

    @override_settings(FARMING_ASSISTANT_OLLAMA_TIMEOUT_SECONDS=120)
    @patch("farming_assistant.ollama.requests.post")
    def test_handles_ollama_timeout_and_unavailable_service(self, post):
        self.authenticate(self.farmer_token)
        payload = {"question": "How do I grow ragi?", "language": "en"}

        post.side_effect = requests.exceptions.Timeout
        timeout_response = self.client.post(self.url, payload, format="json")
        self.assertEqual(timeout_response.status_code, 504)
        self.assertEqual(post.call_args.kwargs["timeout"], (5, 120))

        post.side_effect = requests.exceptions.ConnectionError
        unavailable_response = self.client.post(
            self.url,
            payload,
            format="json",
        )
        self.assertEqual(unavailable_response.status_code, 503)

    @override_settings(
        OLLAMA_BASE_URL="http://test-user:test-password@localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_logs_url_validation_failure_without_sensitive_values(self, post):
        question = "private farmer question"

        with self.assertLogs("farming_assistant.ollama", level="WARNING") as logs:
            with self.assertRaises(OllamaUnavailableError):
                generate_answer({"question": question, "language": "en"}, [])

        post.assert_not_called()
        self.assertIn("URL validation failed", logs.output[0])
        self.assertNotIn(question, "\n".join(logs.output))
        self.assertNotIn("test-password", "\n".join(logs.output))

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_logs_connection_failure_without_exception_details(self, post):
        question = "private farmer question"
        post.side_effect = requests.exceptions.ConnectionError(question)

        with self.assertLogs("farming_assistant.ollama", level="WARNING") as logs:
            with self.assertRaises(OllamaUnavailableError):
                generate_answer({"question": question, "language": "en"}, [])

        self.assertIn("connection failure", logs.output[0])
        self.assertNotIn(question, "\n".join(logs.output))

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_logs_http_status_without_response_body(self, post):
        question = "private farmer question"
        response = Mock()
        error_response = Mock(status_code=503, text=question)
        response.raise_for_status.side_effect = requests.exceptions.HTTPError(
            response=error_response
        )
        post.return_value = response

        with self.assertLogs("farming_assistant.ollama", level="WARNING") as logs:
            with self.assertRaises(OllamaUnavailableError):
                generate_answer({"question": question, "language": "en"}, [])

        logged = "\n".join(logs.output)
        self.assertIn("status_code=503", logged)
        self.assertNotIn(question, logged)
        self.assertNotIn("text=", logged)

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_logs_other_request_exception_type_only(self, post):
        question = "private farmer question"
        post.side_effect = requests.exceptions.RequestException(question)

        with self.assertLogs("farming_assistant.ollama", level="WARNING") as logs:
            with self.assertRaises(OllamaUnavailableError):
                generate_answer({"question": question, "language": "en"}, [])

        logged = "\n".join(logs.output)
        self.assertIn("RequestException", logged)
        self.assertNotIn(question, logged)

    @patch("farming_assistant.ollama.requests.post")
    def test_handles_malformed_ollama_content(self, post):
        malformed_response = Mock()
        malformed_response.raise_for_status.return_value = None
        malformed_response.json.return_value = {
            "message": {"content": '{"answer":'}
        }
        post.return_value = malformed_response
        self.authenticate(self.farmer_token)

        response = self.client.post(
            self.url,
            {"question": "How do I grow ragi?", "language": "en"},
            format="json",
        )

        self.assertEqual(response.status_code, 502)
        self.assertIn("detail", response.data)

    def test_knowledge_retrieval_returns_only_requested_language(self):
        entries = retrieve_knowledge(
            "How can I manage pests in my crop?",
            "kn",
        )

        self.assertTrue(entries)
        self.assertTrue(all(entry["language"] == "kn" for entry in entries))

    def test_retrieves_crop_and_topic_entries_in_both_languages(self):
        examples = (
            ("ರಾಗಿ ಬೆಳೆಗೆ ಹೇಗೆ ಬೆಳೆಯಬೇಕು?", "kn", "", "ragi-introduction"),
            ("How do I grow ragi?", "en", "", "ragi-introduction"),
            (
                "ಟೊಮೇಟೊ ಬೆಳೆಯಲ್ಲಿ ಯಾವ ರೋಗಗಳು ಬರುತ್ತವೆ?",
                "kn",
                "",
                "tomato-pests-diseases",
            ),
            (
                "What are common tomato diseases?",
                "en",
                "",
                "tomato-pests-diseases",
            ),
            (
                "ರಾಗಿ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?",
                "kn",
                "",
                "ragi-nutrient-management",
            ),
            (
                "What fertilizer guidance is available for ragi?",
                "en",
                "",
                "ragi-nutrient-management",
            ),
            (
                "What pests affect tomato?",
                "en",
                "tomato",
                "tomato-pests-diseases",
            ),
        )

        for question, language, crop, expected_id in examples:
            with self.subTest(question=question, language=language):
                entries = retrieve_knowledge(question, language, crop=crop)
                self.assertIn(expected_id, [entry["id"] for entry in entries])

    def test_paired_knowledge_has_localized_content_and_source_metadata(self):
        for question, language, entry_id, expected_content_key in (
            ("How do I grow ragi?", "en", "ragi-introduction", "content_en"),
            ("ರಾಗಿ ಬೆಳೆಗೆ ಹೇಗೆ ಬೆಳೆಯಬೇಕು?", "kn", "ragi-introduction", "content_kn"),
            ("How do I grow tomato?", "en", "tomato-introduction", "content_en"),
            ("ಟೊಮೇಟೊ ಬೆಳೆ ಬಗ್ಗೆ ತಿಳಿಸಿ", "kn", "tomato-introduction", "content_kn"),
        ):
            with self.subTest(entry=entry_id, language=language):
                entries = retrieve_knowledge(question, language)
                entry = next(item for item in entries if item["id"] == entry_id)
                self.assertEqual(entry["language"], language)
                self.assertEqual(entry["content"], entry[expected_content_key])
                self.assertTrue(entry["source"]["organization"])
                self.assertTrue(entry["source"]["url"].startswith("https://"))
                self.assertEqual(entry["source"]["reviewed_on"], "2026-12-04")
                self.assertEqual(entry["crop"], entry_id.split("-")[0])
                self.assertTrue(entry["topic"])

    @patch("farming_assistant.ollama.requests.post")
    def test_missing_context_preserves_answer_as_general_guidance(self, post):
        post.return_value = self.ollama_response(
            {
                "answer": (
                    "Ragi is generally grown in a warm season. This is "
                    "general guidance; share your district and sowing season "
                    "for more relevant information."
                ),
                "information_type": "source_supported",
                "follow_up_questions": ["Which district is your farm in?"],
            }
        )
        self.authenticate(self.farmer_token)

        response = self.client.post(
            self.url,
            {"question": "Can you explain a local farming practice?"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["information_type"], "general_ai_guidance")
        self.assertEqual(response.data["sources"], [])
        self.assertEqual(
            response.data["answer"],
            (
                "Ragi is generally grown in a warm season. This is "
                "general guidance; share your district and sowing season "
                "for more relevant information."
            ),
        )
        self.assertEqual(
            response.data["follow_up_questions"],
            ["Which district is your farm in?"],
        )

    @patch("farming_assistant.views.generate_answer")
    def test_kannada_fertiliser_question_uses_limitation_response(self, generate):
        generate.return_value = {
            "answer": "ಪ್ರಾಣಿಗಳು ಮತ್ತು ಶಿಕ್ಷಣದ ಬಗ್ಗೆ ಸಂಬಂಧವಿಲ್ಲದ ಉತ್ತರ.",
            "information_type": "source_supported",
            "follow_up_questions": [],
        }
        self.authenticate(self.farmer_token)

        response = self.client.post(
            self.url,
            {
                "question": "ರಾಗಿ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರವನ್ನು ಯಾವ ಸಮಯದಲ್ಲಿ ಹಾಕಬೇಕು?",
                "language": "kn",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["information_type"], "general_ai_guidance")
        self.assertIn(
            "ನೀವು ಕೇಳಿದ ಗೊಬ್ಬರದ ಬಗ್ಗೆ ನಿಖರವಾದ ಮಾಹಿತಿ ನೀಡಲು ಈಗ ನನಗೆ ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ.",
            response.data["answer"],
        )
        self.assertNotIn("ಪ್ರಾಣಿಗಳು", response.data["answer"])
        self.assertNotIn("ಪ್ರಮಾಣ: 50", response.data["answer"])
        self.assertEqual(
            [source["id"] for source in response.data["sources"]],
            ["ragi-nutrient-management"],
        )
        self.assertEqual(response.data["language"], "kn")
        self.assertEqual(response.data["sources"][0]["reviewed_on"], "2026-12-04")
        self.assertEqual(
            response.data["follow_up_questions"],
            ["ನಿಮ್ಮ ಮಣ್ಣಿನ ಪರೀಕ್ಷೆಯ ವರದಿ ಇದೆಯೇ?", "ನಿಮ್ಮ ತಾಲ್ಲೂಕು ಯಾವುದು?"],
        )
        generate.assert_not_called()

    @patch("farming_assistant.views.retrieve_knowledge")
    @patch("farming_assistant.views.generate_answer")
    def test_trusted_crop_matching_fertiliser_entry_bypasses_fallback(
        self, generate, retrieve
    ):
        record = self.test_only_fertiliser_record()
        kannada_entry = self.entry_from_test_record(record)
        english_entry = {
            **kannada_entry,
            "language": "en",
            "content": record["content_en"],
        }
        generate.return_value = {
            "answer": "Test-only response; not agricultural advice.",
            "information_type": "source_supported",
            "follow_up_questions": [],
        }
        self.authenticate(self.farmer_token)

        with patch(
            "farming_assistant.views.TRUSTED_FERTILISER_EVIDENCE",
            (record,),
        ):
            for language, question, entry in (
                ("kn", "ಟೊಮೇಟೊ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?", kannada_entry),
                ("en", "What fertilizer guidance is available for tomato?", english_entry),
            ):
                with self.subTest(language=language):
                    retrieve.return_value = [entry]
                    response = self.client.post(
                        self.url,
                        {
                            "question": question,
                            "language": language,
                            "crop": "tomato",
                        },
                        format="json",
                    )

                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(
                        response.data["information_type"],
                        "source_supported",
                    )
                    self.assertEqual(
                        response.data["answer"],
                        "Test-only response; not agricultural advice.",
                    )
        self.assertEqual(generate.call_count, 2)

    def test_empty_trusted_registry_keeps_current_crop_entries_on_fallback(self):
        examples = (
            ("ರಾಗಿ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?", "ragi"),
            ("ಟೊಮೇಟೊ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?", "tomato"),
        )
        for question, crop in examples:
            with self.subTest(crop=crop):
                entries = retrieve_knowledge(question, "kn", crop=crop)
                self.assertTrue(entries)
                self.assertTrue(
                    _needs_fertiliser_fallback(
                        {
                            "question": question,
                            "language": "kn",
                            "crop": crop,
                        },
                        entries,
                    )
                )

    def test_fabricated_source_and_section_do_not_match_registry(self):
        record = self.test_only_fertiliser_record()
        entry = self.entry_from_test_record(record)
        question = {
            "question": "ಟೊಮೇಟೊ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?",
            "language": "kn",
            "crop": "tomato",
        }

        forged_cases = []
        forged_url = self.entry_from_test_record(record)
        forged_url["source"]["url"] = "https://example.invalid/fake"
        forged_url["fertiliser_evidence"]["source_url"] = (
            "https://example.invalid/fake"
        )
        forged_cases.append(forged_url)

        forged_section = self.entry_from_test_record(record)
        forged_section["fertiliser_evidence"]["source_section"] = (
            "Fabricated document section"
        )
        forged_cases.append(forged_section)

        with patch(
            "farming_assistant.views.TRUSTED_FERTILISER_EVIDENCE",
            (record,),
        ):
            for entry in forged_cases:
                with self.subTest(entry=entry):
                    self.assertFalse(
                        _has_trusted_fertiliser_evidence(entry, question)
                    )
                    self.assertTrue(
                        _needs_fertiliser_fallback(
                            question,
                            [entry],
                        )
                    )

    def test_missing_crop_and_crop_aliases_are_handled(self):
        record = self.test_only_fertiliser_record("ragi")
        entry = self.entry_from_test_record(record)
        with patch(
            "farming_assistant.views.TRUSTED_FERTILISER_EVIDENCE",
            (record,),
        ):
            self.assertTrue(
                _needs_fertiliser_fallback(
                    {"question": "ಗೊಬ್ಬರದ ಬಗ್ಗೆ ತಿಳಿಸಿ", "language": "kn"},
                    [entry],
                )
            )

            for data in (
                {
                    "question": "What fertilizer guidance for finger millet?",
                    "language": "kn",
                },
                {
                    "question": "ರಾಗಿ ಬೆಳೆಗೆ ಗೊಬ್ಬರದ ಬಗ್ಗೆ ತಿಳಿಸಿ",
                    "language": "kn",
                    "crop": "finger millet",
                },
            ):
                with self.subTest(data=data):
                    self.assertFalse(
                        _needs_fertiliser_fallback(data, [entry])
                    )

    def test_ragi_evidence_cannot_support_tomato(self):
        record = self.test_only_fertiliser_record("ragi")
        entry = self.entry_from_test_record(record)
        question = {
            "question": "ಟೊಮೇಟೊ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?",
            "language": "kn",
            "crop": "tomato",
        }
        with patch(
            "farming_assistant.views.TRUSTED_FERTILISER_EVIDENCE",
            (record,),
        ):
            self.assertTrue(
                _needs_fertiliser_fallback(question, [entry])
            )

    def test_malformed_evidence_and_boolean_only_entry_are_rejected(self):
        record = self.test_only_fertiliser_record()
        entry = self.entry_from_test_record(record)
        question = {
            "question": "ಟೊಮೇಟೊ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?",
            "language": "kn",
            "crop": "tomato",
        }
        malformed_entries = []
        for value in (None, [], "unstructured"):
            malformed = self.entry_from_test_record(record)
            malformed["fertiliser_evidence"] = value
            malformed_entries.append(malformed)

        malformed_claim = self.entry_from_test_record(record)
        malformed_claim["fertiliser_evidence"]["claim"] = []
        malformed_entries.append(malformed_claim)

        malformed_review_date = self.entry_from_test_record(record)
        malformed_review_date["fertiliser_evidence"]["reviewed_on"] = "not-a-date"
        malformed_entries.append(malformed_review_date)

        boolean_only = self.entry_from_test_record(record)
        boolean_only.pop("fertiliser_evidence")
        boolean_only["fertiliser_recommendation_verified"] = True
        boolean_only["evidence_status"] = "verified"
        malformed_entries.append(boolean_only)

        with patch(
            "farming_assistant.views.TRUSTED_FERTILISER_EVIDENCE",
            (record,),
        ):
            for malformed in malformed_entries:
                with self.subTest(entry=malformed):
                    self.assertFalse(
                        _has_trusted_fertiliser_evidence(malformed, question)
                    )
                    self.assertTrue(
                        _needs_fertiliser_fallback(
                            question,
                            [malformed],
                        )
                    )

    def test_untrusted_evidence_status_and_generic_soil_advice_do_not_bypass(self):
        record = self.test_only_fertiliser_record()
        entry = self.entry_from_test_record(record)
        entry["evidence_status"] = "verified"
        entry["fertiliser_recommendation_verified"] = True
        entry["content"] = "ಮಣ್ಣಿನ ಪರೀಕ್ಷೆ ಮಾಡಿಸಿ ಸ್ಥಳೀಯ ಸಲಹೆ ಪಡೆಯಿರಿ."
        question = {
            "question": "ಟೊಮೇಟೊ ಬೆಳೆಗೆ ಯಾವ ಗೊಬ್ಬರ ಹಾಕಬೇಕು?",
            "language": "kn",
            "crop": "tomato",
        }
        with patch(
            "farming_assistant.views.TRUSTED_FERTILISER_EVIDENCE",
            (record,),
        ):
            self.assertTrue(
                _needs_fertiliser_fallback(question, [entry])
            )

    def test_fertiliser_fallback_is_shared_by_both_languages(self):
        self.assertTrue(
            _needs_fertiliser_fallback(
                {
                    "question": "What fertilizer should I use for ragi?",
                    "language": "en",
                    "crop": "ragi",
                },
                [],
            )
        )
        self.assertFalse(
            _needs_fertiliser_fallback(
                {"question": "ರಾಗಿ ಬೆಳೆಯನ್ನು ಹೇಗೆ ಬೆಳೆಸುವುದು?", "language": "kn"},
                [],
            )
        )

    @patch("farming_assistant.views.generate_answer")
    def test_english_fertiliser_questions_return_safe_crop_specific_answers(
        self, generate
    ):
        self.authenticate(self.farmer_token)

        for question, crop, expected_source in (
            (
                "What fertilizer should I use for Ragi?",
                "ragi",
                "ragi-nutrient-management",
            ),
            (
                "What fertilizer should I use for Tomato?",
                "tomato",
                "tomato-nutrient-management",
            ),
        ):
            with self.subTest(crop=crop):
                response = self.client.post(
                    self.url,
                    {"question": question, "language": "en", "crop": crop},
                    format="json",
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.data["information_type"],
                    "general_ai_guidance",
                )
                answer = response.data["answer"].casefold()
                self.assertIn("verified, current fertilizer recommendation", answer)
                self.assertIn(
                    "not guess the fertilizer type, quantity, or application timing",
                    answer,
                )
                self.assertIn("soil-test report", answer)
                self.assertIn("agriculture department", answer)
                self.assertIn("kvk", answer)
                self.assertIn("share your soil-test report", answer)
                self.assertEqual(
                    [source["id"] for source in response.data["sources"]],
                    [expected_source],
                )
        generate.assert_not_called()

    @override_settings(
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="llama3.2:1b",
        FARMING_ASSISTANT_OLLAMA_TIMEOUT_SECONDS=120,
    )
    @patch("farming_assistant.ollama.requests.post")
    def test_extracts_answer_from_ollama_chat_message_content(self, post):
        answer_payload = {
            "answer": "Share the crop and district for tailored guidance.",
            "information_type": "general_ai_guidance",
            "follow_up_questions": ["Which crop are you growing?"],
        }
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "model": "llama3.2:1b",
            "message": {
                "role": "assistant",
                "content": json.dumps(answer_payload),
            },
            "done": True,
        }
        post.return_value = response

        result = generate_answer(
            {
                "question": "How do I grow ragi?",
                "language": "en",
            },
            [],
        )

        self.assertEqual(result["answer"], answer_payload["answer"])
        self.assertEqual(
            result["information_type"],
            "general_ai_guidance",
        )
        self.assertEqual(
            result["follow_up_questions"],
            ["Which crop are you growing?"],
        )
        self.assertEqual(
            post.call_args.args[0],
            "http://localhost:11434/api/chat",
        )
        self.assertEqual(post.call_args.kwargs["json"]["model"], "llama3.2:1b")
        self.assertEqual(post.call_args.kwargs["timeout"], (5, 120))
        self.assertEqual(
            post.call_args.kwargs["json"]["options"]["num_predict"],
            384,
        )
