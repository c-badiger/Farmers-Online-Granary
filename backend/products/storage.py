from django.conf import settings

from config.storage import SupabaseStorage


class SupabaseMediaStorage(SupabaseStorage):
    def _bucket_for_name(self, name):
        if self._object_name(name).startswith("quality_reports/"):
            return settings.SUPABASE_PRIVATE_BUCKET
        return settings.SUPABASE_PUBLIC_BUCKET

    def _is_public(self, name):
        return not self._object_name(name).startswith("quality_reports/")
