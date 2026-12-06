from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateVerificationStorage(FileSystemStorage):
    def __init__(self, location=None, base_url="/private-verification-documents/"):
        self._private_location = location
        super().__init__(location=None, base_url=base_url)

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
