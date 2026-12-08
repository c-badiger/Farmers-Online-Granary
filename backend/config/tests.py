import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import TestCase


BACKEND_DIR = Path(__file__).resolve().parent.parent
SETTINGS_PROBE = """
import json
import os
from unittest.mock import patch

with patch("dotenv.load_dotenv"):
    import config.settings as settings

database = settings.DATABASES["default"]
print(json.dumps({
    "name": database["NAME"],
    "host": database["HOST"],
    "port": database["PORT"],
    "options": database.get("OPTIONS", {}),
    "user_matches": database["USER"] == os.environ["DB_USER"],
    "password_matches": database["PASSWORD"] == os.environ["DB_PASSWORD"],
    "static_root": str(settings.STATIC_ROOT),
    "static_backend": settings.STORAGES["staticfiles"]["BACKEND"],
    "whitenoise_middleware": (
        "whitenoise.middleware.WhiteNoiseMiddleware" in settings.MIDDLEWARE
    ),
    "frontend_origins": settings.CORS_ALLOWED_ORIGINS,
    "csrf_origins": settings.CSRF_TRUSTED_ORIGINS,
    "proxy_ssl_header": getattr(settings, "SECURE_PROXY_SSL_HEADER", None),
    "supabase_storage_enabled": settings.SUPABASE_STORAGE_ENABLED,
    "default_storage": settings.STORAGES["default"]["BACKEND"],
}))
"""


class DatabaseSettingsTests(TestCase):
    def run_settings_probe(self, **overrides):
        environment = os.environ.copy()
        for name in (
            "DB_NAME",
            "DB_USER",
            "DB_PASSWORD",
            "DB_HOST",
            "DB_PORT",
            "DJANGO_DEBUG",
            "DJANGO_ALLOWED_HOSTS",
            "DJANGO_SECRET_KEY",
            "FRONTEND_ORIGINS",
            "SUPABASE_URL",
            "SUPABASE_SECRET_KEY",
        ):
            environment.pop(name, None)

        environment.update(
            {
                "DB_USER": "test-user",
                "DB_PASSWORD": "test-password",
                "DJANGO_SECRET_KEY": "test-secret",
                **overrides,
            }
        )
        result = subprocess.run(
            [sys.executable, "-c", SETTINGS_PROBE],
            cwd=BACKEND_DIR,
            env=environment,
            capture_output=True,
            check=True,
            text=True,
        )
        return json.loads(result.stdout)

    def test_local_defaults_preserve_environment_credentials_without_ssl(self):
        settings = self.run_settings_probe(DJANGO_DEBUG="true")

        self.assertEqual(settings["name"], "farmers_granary")
        self.assertEqual(settings["host"], "localhost")
        self.assertEqual(settings["port"], "5432")
        self.assertTrue(settings["user_matches"])
        self.assertTrue(settings["password_matches"])
        self.assertEqual(settings["options"], {})
        self.assertFalse(settings["supabase_storage_enabled"])
        self.assertEqual(
            settings["default_storage"],
            "django.core.files.storage.FileSystemStorage",
        )
        self.assertEqual(
            settings["static_backend"],
            "django.contrib.staticfiles.storage.StaticFilesStorage",
        )
        self.assertFalse(settings["whitenoise_middleware"])
        self.assertIn("http://localhost:5173", settings["frontend_origins"])

    def test_production_uses_database_environment_and_requires_ssl(self):
        settings = self.run_settings_probe(
            DJANGO_DEBUG="false",
            DJANGO_ALLOWED_HOSTS="example.onrender.com",
            DB_NAME="production_db",
            DB_HOST="db.example.supabase.co",
            DB_PORT="6543",
            SUPABASE_URL="https://project.supabase.co",
            SUPABASE_SECRET_KEY="test-supabase-secret",
            FRONTEND_ORIGINS=(
                "https://granary.example.vercel.app,"
                "https://preview-granary.vercel.app/"
            ),
        )

        self.assertEqual(settings["name"], "production_db")
        self.assertEqual(settings["host"], "db.example.supabase.co")
        self.assertEqual(settings["port"], "6543")
        self.assertTrue(settings["user_matches"])
        self.assertTrue(settings["password_matches"])
        self.assertEqual(settings["options"], {"sslmode": "require"})
        self.assertTrue(settings["supabase_storage_enabled"])
        self.assertEqual(
            settings["default_storage"],
            "products.storage.SupabaseMediaStorage",
        )
        self.assertTrue(settings["static_root"].endswith("staticfiles"))
        self.assertEqual(
            settings["static_backend"],
            "whitenoise.storage.CompressedManifestStaticFilesStorage",
        )
        self.assertTrue(settings["whitenoise_middleware"])
        self.assertIn(
            "https://granary.example.vercel.app",
            settings["frontend_origins"],
        )
        self.assertIn(
            "https://granary.example.vercel.app",
            settings["csrf_origins"],
        )
        self.assertNotIn("http://localhost:5173", settings["frontend_origins"])
        self.assertEqual(
            settings["proxy_ssl_header"],
            ["HTTP_X_FORWARDED_PROTO", "https"],
        )

    def test_production_requires_supabase_storage_configuration(self):
        environment = os.environ.copy()
        for name in (
            "DB_NAME",
            "DB_USER",
            "DB_PASSWORD",
            "DB_HOST",
            "DB_PORT",
            "DJANGO_DEBUG",
            "DJANGO_ALLOWED_HOSTS",
            "DJANGO_SECRET_KEY",
            "SUPABASE_URL",
            "SUPABASE_SECRET_KEY",
        ):
            environment.pop(name, None)
        environment.update(
            {
                "DB_USER": "test-user",
                "DB_PASSWORD": "test-password",
                "DJANGO_DEBUG": "false",
                "DJANGO_ALLOWED_HOSTS": "example.onrender.com",
                "DJANGO_SECRET_KEY": "test-secret",
            }
        )

        result = subprocess.run(
            [sys.executable, "-c", SETTINGS_PROBE],
            cwd=BACKEND_DIR,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "SUPABASE_URL and SUPABASE_SECRET_KEY must be configured",
            result.stderr,
        )
        self.assertNotIn("test-secret", result.stderr)
