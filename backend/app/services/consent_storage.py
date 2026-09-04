import os
import re
import tempfile
from pathlib import Path, PurePosixPath
from typing import BinaryIO, Iterator

from app.core.config import get_settings


class InvalidStorageKey(ValueError):
    pass


class InvalidConsentDocument(ValueError):
    pass


class ConsentDocumentTooLarge(ValueError):
    pass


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

    def save_pdf(self, key: str, source: BinaryIO, max_bytes: int) -> int:
        destination = self._resolve(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp_path: Path | None = None
        total = 0
        signature = b""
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
                    output.write(chunk)
                if total == 0:
                    raise InvalidConsentDocument("Consent document must not be empty.")
                if signature != b"%PDF-":
                    raise InvalidConsentDocument("Uploaded document is not a valid PDF.")
                output.flush()
                os.fsync(output.fileno())
            os.replace(temp_path, destination)
            temp_path = None
            return total
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def open(self, key: str) -> BinaryIO:
        return self._resolve(key).open("rb")

    def delete(self, key: str) -> None:
        self._resolve(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._resolve(key).is_file()


def get_consent_document_storage() -> LocalConsentDocumentStorage:
    return LocalConsentDocumentStorage(get_settings().consent_storage_path)


def iter_file(handle: BinaryIO, chunk_size: int = 64 * 1024) -> Iterator[bytes]:
    try:
        while chunk := handle.read(chunk_size):
            yield chunk
    finally:
        handle.close()
