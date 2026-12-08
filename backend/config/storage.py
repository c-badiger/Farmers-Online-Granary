import mimetypes
from urllib.parse import quote

import requests
from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, Storage
from django.core.files.utils import validate_file_name


class SupabaseStorageError(Exception):
    pass


class SupabaseStorage(Storage):
    bucket_name = None
    public = False
    timeout = 20

    def __init__(self, local_location=None, local_base_url=None):
        self.local_location = local_location
        self.local_base_url = local_base_url

    @property
    def uses_supabase(self):
        return settings.SUPABASE_STORAGE_ENABLED

    def _local_storage(self):
        return FileSystemStorage(
            location=self.local_location,
            base_url=self.local_base_url,
        )

    def _bucket_for_name(self, name):
        return self.bucket_name

    def _is_public(self, name):
        return self.public

    def _object_name(self, name):
        if "\\" in name:
            raise SuspiciousFileOperation("Invalid storage path.")
        validate_file_name(name, allow_relative_path=True)
        return name

    def _bucket_url(self, name):
        bucket = quote(self._bucket_for_name(name), safe="")
        return (
            f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/{bucket}"
        )

    def _object_url(self, name, *, info=False):
        bucket_url = self._bucket_url(name)
        object_name = quote(self._object_name(name), safe="/")
        if info:
            bucket_url = bucket_url.replace("/object/", "/object/info/", 1)
        return (
            f"{bucket_url}/{object_name}"
        )

    def _headers(self, name=None, content=None):
        secret_key = settings.SUPABASE_SECRET_KEY
        headers = {
            "apikey": secret_key,
        }
        if content is not None:
            headers["Content-Type"] = (
                getattr(content, "content_type", None)
                or mimetypes.guess_type(name)[0]
                or "application/octet-stream"
            )
            headers["x-upsert"] = "false"
        return headers

    def _request(
        self,
        method,
        url,
        *,
        name=None,
        content=None,
        allow_not_found=False,
        **kwargs,
    ):
        try:
            response = requests.request(
                method,
                url,
                headers=self._headers(name=name, content=content),
                timeout=self.timeout,
                allow_redirects=False,
                **kwargs,
            )
        except requests.RequestException as exc:
            raise SupabaseStorageError(
                "Supabase Storage request failed."
            ) from exc

        if response.status_code == 404 and allow_not_found:
            return response
        if not 200 <= response.status_code < 300:
            response.close()
            raise SupabaseStorageError(
                f"Supabase Storage returned HTTP {response.status_code}."
            )
        return response

    def _open(self, name, mode="rb"):
        if not self.uses_supabase:
            return self._local_storage().open(name, mode)
        if mode not in ("rb", "r"):
            raise ValueError("Supabase objects can only be opened for reading.")

        url = self._object_url(name)
        try:
            response = requests.request(
                "GET",
                url,
                headers=self._headers(),
                timeout=self.timeout,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise SupabaseStorageError(
                "Supabase Storage download failed."
            ) from exc
        if response.status_code == 404:
            response.close()
            raise FileNotFoundError(name)
        if not 200 <= response.status_code < 300:
            status_code = response.status_code
            response.close()
            raise SupabaseStorageError(
                f"Supabase Storage returned HTTP {status_code}."
            )
        try:
            return ContentFile(response.content, name=name)
        finally:
            response.close()

    def _save(self, name, content):
        if not self.uses_supabase:
            return self._local_storage()._save(name, content)

        name = self._object_name(name)
        if hasattr(content, "seek"):
            content.seek(0)
        response = self._request(
            "POST",
            self._object_url(name),
            name=name,
            content=content,
            data=content,
        )
        response.close()
        return name

    def delete(self, name):
        if not self.uses_supabase:
            return self._local_storage().delete(name)

        response = self._request(
            "DELETE",
            self._bucket_url(name),
            json={"prefixes": [self._object_name(name)]},
            allow_not_found=True,
        )
        response.close()

    def exists(self, name):
        if not self.uses_supabase:
            return self._local_storage().exists(name)

        try:
            response = requests.request(
                "GET",
                self._object_url(name, info=True),
                headers=self._headers(),
                timeout=self.timeout,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise SupabaseStorageError(
                "Supabase Storage availability check failed."
            ) from exc
        if response.status_code == 404:
            response.close()
            return False
        if not 200 <= response.status_code < 300:
            status_code = response.status_code
            response.close()
            raise SupabaseStorageError(
                f"Supabase Storage returned HTTP {status_code}."
            )
        response.close()
        return True

    def size(self, name):
        if not self.uses_supabase:
            return self._local_storage().size(name)

        response = self._request(
            "GET",
            self._object_url(name, info=True),
        )
        try:
            metadata = response.json().get("metadata", {})
            return int(metadata["size"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SupabaseStorageError(
                "Supabase Storage returned invalid object metadata."
            ) from exc
        finally:
            response.close()

    def path(self, name):
        if self.uses_supabase:
            raise NotImplementedError(
                "Supabase Storage objects do not have a local filesystem path."
            )
        return self._local_storage().path(name)

    def url(self, name):
        if not self.uses_supabase:
            return self._local_storage().url(name)
        if not self._is_public(name):
            raise ValueError("Private Supabase Storage objects have no public URL.")

        bucket = quote(self._bucket_for_name(name), safe="")
        object_name = quote(self._object_name(name), safe="/")
        return (
            f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/public/"
            f"{bucket}/{object_name}"
        )
