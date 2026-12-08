from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import requests
from django.core.files.base import ContentFile
from django.test import override_settings

from accounts.storage import PrivateVerificationStorage
from config.storage import SupabaseStorageError
from fpos.storage import PrivateFPORegistrationStorage
from .storage import SupabaseMediaStorage


def make_response(status_code, content=b""):
    response = requests.Response()
    response.status_code = status_code
    response._content = content
    response._content_consumed = True
    return response


class SupabaseStorageTests(TestCase):
    settings = {
        "SUPABASE_STORAGE_ENABLED": True,
        "SUPABASE_URL": "https://project.supabase.co",
        "SUPABASE_SECRET_KEY": "test-server-secret",
        "SUPABASE_PUBLIC_BUCKET": "granary-public",
        "SUPABASE_PRIVATE_BUCKET": "granary-private",
    }

    @override_settings(**settings)
    def test_media_and_sensitive_documents_route_to_separate_buckets(self):
        media_storage = SupabaseMediaStorage()
        self.assertEqual(
            media_storage._bucket_for_name("products/wheat.png"),
            "granary-public",
        )
        self.assertEqual(
            media_storage._bucket_for_name("profile_pictures/farmer.png"),
            "granary-public",
        )
        self.assertEqual(
            media_storage._bucket_for_name("quality_reports/report.png"),
            "granary-private",
        )
        self.assertEqual(
            PrivateVerificationStorage()._bucket_for_name("farmers/proof.pdf"),
            "granary-private",
        )
        self.assertEqual(
            PrivateFPORegistrationStorage()._bucket_for_name(
                "registrations/registration.pdf"
            ),
            "granary-private",
        )

        self.assertEqual(
            media_storage.url("products/wheat.png"),
            "https://project.supabase.co/storage/v1/object/public/"
            "granary-public/products/wheat.png",
        )
        for storage, name in (
            (media_storage, "quality_reports/report.png"),
            (PrivateVerificationStorage(), "farmers/proof.pdf"),
            (PrivateFPORegistrationStorage(), "registrations/document.pdf"),
        ):
            with self.assertRaises(ValueError):
                storage.url(name)

    @override_settings(**settings)
    @patch("config.storage.requests.request")
    def test_upload_retrieval_and_deletion_use_supabase_storage_api(
        self,
        request,
    ):
        request.side_effect = [
            make_response(404),
            make_response(200),
            make_response(200, b"image bytes"),
            make_response(404),
        ]
        storage = SupabaseMediaStorage()

        name = storage.save("products/wheat.png", ContentFile(b"image bytes"))
        self.assertEqual(name, "products/wheat.png")
        self.assertEqual(storage.open(name).read(), b"image bytes")
        storage.delete(name)

        calls = request.call_args_list
        self.assertEqual(calls[0].args[0], "GET")
        self.assertIn("/object/info/granary-public/products/wheat.png", calls[0].args[1])
        self.assertEqual(calls[1].args[0], "POST")
        self.assertIn("/object/granary-public/products/wheat.png", calls[1].args[1])
        self.assertEqual(calls[2].args[0], "GET")
        self.assertEqual(calls[3].args[0], "DELETE")
        self.assertEqual(
            calls[3].kwargs["json"],
            {"prefixes": ["products/wheat.png"]},
        )
        self.assertEqual(
            calls[1].kwargs["headers"]["apikey"],
            "test-server-secret",
        )
        self.assertNotIn("Authorization", calls[1].kwargs["headers"])
        self.assertNotIn("test-server-secret", calls[1].args[1])

    @override_settings(**settings)
    @patch("config.storage.requests.request")
    def test_private_upload_never_uses_public_bucket(self, request):
        request.side_effect = [make_response(404), make_response(200)]
        storage = PrivateVerificationStorage()

        saved_name = storage.save(
            "farmers/proof.pdf",
            ContentFile(b"%PDF-1.4"),
        )

        self.assertEqual(saved_name, "farmers/proof.pdf")
        self.assertIn("granary-private", request.call_args_list[0].args[1])
        self.assertIn("granary-private", request.call_args_list[1].args[1])
        self.assertNotIn("public", request.call_args_list[1].args[1])

    @override_settings(SUPABASE_STORAGE_ENABLED=False)
    def test_filesystem_fallback_supports_upload_retrieval_and_deletion(self):
        with TemporaryDirectory() as location:
            storage = PrivateVerificationStorage(location=location)
            saved_name = storage.save(
                "farmers/proof.pdf",
                ContentFile(b"%PDF-1.4"),
            )

            self.assertEqual(saved_name, "farmers/proof.pdf")
            self.assertEqual(storage.open(saved_name).read(), b"%PDF-1.4")
            self.assertTrue(storage.exists(saved_name))
            storage.delete(saved_name)
            self.assertFalse(storage.exists(saved_name))

    @override_settings(**settings)
    @patch("config.storage.requests.request")
    def test_storage_errors_do_not_include_the_secret_key(self, request):
        request.side_effect = [make_response(404), make_response(403)]
        storage = SupabaseMediaStorage()

        with self.assertRaisesRegex(SupabaseStorageError, "HTTP 403") as error:
            storage.save("products/wheat.png", ContentFile(b"image bytes"))

        self.assertNotIn("test-server-secret", str(error.exception))
