"""Private file storage abstraction with local and S3-compatible backends.

Files are written under server-generated UUID keys. Neither backend is exposed as a
static mount: the API streams bytes only after an authorization check in the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import threading
from typing import Protocol

from app.core.config import settings


class StorageError(RuntimeError):
    """Raised when a storage operation fails or is misconfigured."""

    def __init__(self, detail: str, status_code: int = 500) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class StoredObject:
    key: str
    size_bytes: int
    modified_at: datetime


def safe_key(key: str) -> str:
    """Reject absolute, parent-traversing or Windows-specific keys."""
    candidate = (key or "").strip().replace("\\", "/")
    if not candidate or candidate.startswith("/") or "\x00" in candidate:
        raise StorageError("Invalid storage key", 400)
    parts = PurePosixPath(candidate).parts
    if not parts or any(part in ("..", ".") or not part for part in parts):
        raise StorageError("Invalid storage key", 400)
    if len(parts) > 8:
        raise StorageError("Invalid storage key", 400)
    return "/".join(parts)


class StorageBackend(Protocol):
    name: str

    def save(self, key: str, data: bytes, content_type: str) -> None: ...

    def read(self, key: str) -> bytes: ...

    def delete(self, key: str) -> bool: ...

    def exists(self, key: str) -> bool: ...

    def list_objects(self) -> list[StoredObject]: ...

    def local_path(self, key: str) -> Path | None: ...


class LocalStorage:
    name = "local"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / safe_key(key)).resolve()
        if not path.is_relative_to(self.root) or path == self.root:
            raise StorageError("Invalid storage key", 400)
        return path

    def save(self, key: str, data: bytes, content_type: str) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{threading.get_ident()}.tmp")
        try:
            temporary.write_bytes(data)
            temporary.replace(target)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            raise StorageError(f"Could not write attachment: {exc}") from exc

    def read(self, key: str) -> bytes:
        path = self._path(key)
        if not path.is_file():
            raise StorageError("File is unavailable", 404)
        try:
            return path.read_bytes()
        except OSError as exc:
            raise StorageError(f"Could not read attachment: {exc}") from exc

    def delete(self, key: str) -> bool:
        path = self._path(key)
        try:
            path.unlink(missing_ok=True)
            return True
        except OSError:
            return False

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def list_objects(self) -> list[StoredObject]:
        if not self.root.exists():
            return []
        objects: list[StoredObject] = []
        for path in self.root.rglob("*"):
            if not path.is_file() or path.name.startswith("."):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            key = path.relative_to(self.root).as_posix()
            objects.append(
                StoredObject(
                    key=key,
                    size_bytes=stat.st_size,
                    modified_at=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                )
            )
        return objects

    def local_path(self, key: str) -> Path | None:
        return self._path(key)


class S3Storage:
    """S3-compatible object storage (AWS S3, Cloudflare R2, MinIO, Backblaze B2...)."""

    name = "s3"

    def __init__(self) -> None:
        if not settings.storage_s3_bucket:
            raise StorageError("STORAGE_S3_BUCKET must be configured for the s3 backend")
        self.bucket = settings.storage_s3_bucket
        self.prefix = settings.storage_s3_prefix.strip("/")
        self._client = None
        self._lock = threading.Lock()

    @property
    def client(self):
        if self._client is not None:
            return self._client
        with self._lock:
            if self._client is not None:
                return self._client
            try:
                import boto3  # imported lazily so local installs do not need it
            except ImportError as exc:  # pragma: no cover - deployment configuration
                raise StorageError(
                    "boto3 is required for STORAGE_BACKEND=s3; install backend requirements"
                ) from exc
            self._client = boto3.client(
                "s3",
                region_name=settings.storage_s3_region or None,
                endpoint_url=settings.storage_s3_endpoint_url or None,
                aws_access_key_id=settings.storage_s3_access_key_id or None,
                aws_secret_access_key=settings.storage_s3_secret_access_key or None,
                use_ssl=settings.storage_s3_use_ssl,
            )
            return self._client

    def _key(self, key: str) -> str:
        cleaned = safe_key(key)
        return f"{self.prefix}/{cleaned}" if self.prefix else cleaned

    def save(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=self._key(key),
                Body=data,
                ContentType=content_type,
                CacheControl="private, max-age=0, no-store",
            )
        except Exception as exc:  # pragma: no cover - network errors
            raise StorageError(f"Object storage write failed: {exc}") from exc

    def read(self, key: str) -> bytes:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=self._key(key))
            return response["Body"].read()
        except Exception as exc:  # pragma: no cover - network errors
            raise StorageError("File is unavailable", 404) from exc

    def delete(self, key: str) -> bool:
        try:
            self.client.delete_object(Bucket=self.bucket, Key=self._key(key))
            return True
        except Exception:  # pragma: no cover - network errors
            return False

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=self._key(key))
            return True
        except Exception:  # pragma: no cover - network errors
            return False

    def list_objects(self) -> list[StoredObject]:
        objects: list[StoredObject] = []
        prefix = f"{self.prefix}/" if self.prefix else ""
        token = None
        try:
            while True:
                kwargs = {"Bucket": self.bucket, "Prefix": prefix}
                if token:
                    kwargs["ContinuationToken"] = token
                response = self.client.list_objects_v2(**kwargs)
                for item in response.get("Contents", []):
                    key = item["Key"]
                    if prefix:
                        key = key[len(prefix):]
                    if key:
                        objects.append(
                            StoredObject(
                                key=key,
                                size_bytes=int(item.get("Size", 0)),
                                modified_at=item["LastModified"],
                            )
                        )
                if not response.get("IsTruncated"):
                    break
                token = response.get("NextContinuationToken")
        except Exception as exc:  # pragma: no cover - network errors
            raise StorageError(f"Object storage listing failed: {exc}") from exc
        return objects

    def local_path(self, key: str) -> Path | None:
        return None


def get_storage(scope: str) -> StorageBackend:
    """Return storage for a logical scope ("complaints" or "facilities")."""
    if settings.storage_backend.lower() == "s3":
        return S3Storage()
    if settings.storage_backend.lower() != "local":
        raise StorageError(
            f"Unsupported STORAGE_BACKEND '{settings.storage_backend}'; use local or s3"
        )
    if scope == "complaints":
        return LocalStorage(settings.complaints_upload_dir)
    return LocalStorage(Path(settings.storage_local_dir) / scope)
