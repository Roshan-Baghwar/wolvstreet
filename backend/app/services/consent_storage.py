import os
import re
import tempfile
import hashlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterator

from app.core.config import get_settings


class InvalidStorageKey(ValueError):
    pass


class InvalidConsentDocument(ValueError):
    pass


class ConsentDocumentTooLarge(ValueError):
    pass


@dataclass(frozen=True)
class StoredDocument:
    size_bytes: int
    sha256: str


def sanitize_filename(filename: str | None) -> str:
    name = Path((filename or "signed-consent.pdf").replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", name)[:180]
    return name or "signed-consent.pdf"


class LocalConsentDocumentStorage:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def _resolve(self, key: str) -> Path:
        pure_key = PurePosixPath(key)
        if pure_key.is_absolute() or not pure_key.parts or ".." in pure_key.parts:
            raise InvalidStorageKey("Invalid document storage key.")
        candidate = (self.root / Path(*pure_key.parts)).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise InvalidStorageKey("Invalid document storage key.") from exc
        return candidate

    def save_upload(self, key: str, source: BinaryIO, max_bytes: int, *, require_pdf_signature: bool = False) -> StoredDocument:
        destination = self._resolve(key)
        if destination.exists():
            raise FileExistsError("Document storage key already exists.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        total = 0
        signature = b""
        digest = hashlib.sha256()
        try:
            descriptor, temp_name = tempfile.mkstemp(prefix=".upload-", dir=destination.parent)
            temp_path = Path(temp_name)
            with os.fdopen(descriptor, "wb") as output:
                while chunk := source.read(64 * 1024):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ConsentDocumentTooLarge("Consent document exceeds the upload limit.")
                    if len(signature) < 5:
                        signature += chunk[: 5 - len(signature)]
                    digest.update(chunk)
                    output.write(chunk)
                if total == 0:
                    raise InvalidConsentDocument("Consent document must not be empty.")
                if require_pdf_signature and signature != b"%PDF-":
                    raise InvalidConsentDocument("Uploaded document is not a valid PDF.")
                output.flush()
                os.fsync(output.fileno())
            # Hard-link creation is atomic and refuses an existing destination.
            os.link(temp_path, destination)
            temp_path.unlink()
            temp_path = None
            return StoredDocument(size_bytes=total, sha256=digest.hexdigest())
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def save_pdf(self, key: str, source: BinaryIO, max_bytes: int) -> StoredDocument:
        return self.save_upload(key, source, max_bytes, require_pdf_signature=True)

    def promote_from(self, source_storage: "LocalConsentDocumentStorage", source_key: str, destination_key: str, *, expected_sha256: str, expected_size: int, max_bytes: int) -> StoredDocument:
        with source_storage.open(source_key) as source:
            stored = self.save_upload(destination_key, source, max_bytes)
        if stored.sha256 != expected_sha256 or stored.size_bytes != expected_size:
            self.delete(destination_key)
            raise InvalidConsentDocument("Quarantined document changed before promotion.")
        return stored

    def open(self, key: str) -> BinaryIO:
        return self._resolve(key).open("rb")

    def delete(self, key: str) -> None:
        self._resolve(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()

    def checksum(self, key: str) -> str:
        digest = hashlib.sha256()
        with self.open(key) as handle:
            while chunk := handle.read(64 * 1024):
                digest.update(chunk)
        return digest.hexdigest()

    def keys(self) -> Iterator[str]:
        if not self.root.exists():
            return
        for path in self.root.rglob("*"):
            if path.is_file() and not path.name.startswith(".upload-"):
                yield path.relative_to(self.root).as_posix()


def get_consent_document_storage() -> LocalConsentDocumentStorage:
    return LocalConsentDocumentStorage(get_settings().consent_storage_path)


def get_consent_quarantine_storage() -> LocalConsentDocumentStorage:
    return LocalConsentDocumentStorage(get_settings().consent_quarantine_path)


def iter_file(handle: BinaryIO, chunk_size: int = 64 * 1024) -> Iterator[bytes]:
    try:
        while chunk := handle.read(chunk_size):
            yield chunk
    finally:
        handle.close()
