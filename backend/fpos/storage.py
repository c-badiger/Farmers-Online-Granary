from pathlib import Path

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateFPORegistrationStorage(FileSystemStorage):
    def __init__(self, location=None, base_url="/private-fpo-documents/"):
        if location is None:
            location = Path(settings.BASE_DIR) / "private_media" / "fpos"
        super().__init__(location=location, base_url=base_url)
