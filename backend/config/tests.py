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

    def test_production_uses_database_environment_and_requires_ssl(self):
        settings = self.run_settings_probe(
            DJANGO_DEBUG="false",
            DJANGO_ALLOWED_HOSTS="example.onrender.com",
            DB_NAME="production_db",
            DB_HOST="db.example.supabase.co",
            DB_PORT="6543",
        )

        self.assertEqual(settings["name"], "production_db")
        self.assertEqual(settings["host"], "db.example.supabase.co")
        self.assertEqual(settings["port"], "6543")
        self.assertTrue(settings["user_matches"])
        self.assertTrue(settings["password_matches"])
        self.assertEqual(settings["options"], {"sslmode": "require"})
