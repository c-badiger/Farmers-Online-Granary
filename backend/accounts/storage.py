from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible

from config.storage import SupabaseStorage


@deconstructible
class PrivateVerificationStorage(SupabaseStorage):
    bucket_name = "granary-private"
    public = False

    def __init__(self, location=None, base_url="/private-verification-documents/"):
        self._private_location = location
        self._private_base_url = base_url
        super().__init__()

    @property
    def location(self):
        if self._private_location is not None:
            return str(Path(self._private_location).resolve())

        configured_location = getattr(settings, "PRIVATE_MEDIA_ROOT", None)
        if configured_location:
            return str(Path(configured_location).resolve())

        return str(
            (
                Path(settings.BASE_DIR) / "private_media" / "verification_documents"
            ).resolve()
        )

    def _local_storage(self):
        return FileSystemStorage(
            location=self.location,
            base_url=self._private_base_url,
        )
