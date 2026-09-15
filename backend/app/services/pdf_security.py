from dataclasses import dataclass
from importlib.metadata import version
from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject


VALIDATOR_NAME = "pypdf-structural-policy"
VALIDATOR_VERSION = version("pypdf")


@dataclass(frozen=True)
class PdfValidationResult:
    safe: bool
    reason_code: str
    page_count: int = 0
    object_count: int = 0
    validator_name: str = VALIDATOR_NAME
    validator_version: str = VALIDATOR_VERSION


class _PolicyViolation(Exception):
    def __init__(self, reason_code: str):
        self.reason_code = reason_code


JAVASCRIPT_KEYS = {"/JS", "/JavaScript"}
EMBEDDED_KEYS = {"/EmbeddedFiles", "/EmbeddedFile", "/EF"}
UNSAFE_ACTION_KEYS = {"/OpenAction", "/AA", "/A", "/Launch", "/URI", "/SubmitForm", "/ImportData", "/GoToE"}
ACTIVE_CONTENT_KEYS = {"/RichMedia", "/RichMediaContent", "/Movie", "/Sound", "/Screen", "/XFA"}
UNSAFE_ACTION_TYPES = {"/JavaScript", "/Launch", "/URI", "/SubmitForm", "/ImportData", "/GoToE", "/Rendition", "/Movie", "/Sound"}


def _inspect_graph(root, *, max_objects: int, max_depth: int) -> int:
    pending = [(root, 0)]
    seen_indirect: set[tuple[int, int]] = set()
    seen_direct: set[int] = set()
    count = 0
    while pending:
        value, depth = pending.pop()
        if depth > max_depth:
            raise _PolicyViolation("pdf_object_limit_exceeded")
        if isinstance(value, IndirectObject):
            reference = (value.idnum, value.generation)
            if reference in seen_indirect:
                continue
            seen_indirect.add(reference)
            count += 1
            if count > max_objects:
                raise _PolicyViolation("pdf_object_limit_exceeded")
            value = value.get_object()
        if isinstance(value, (DictionaryObject, ArrayObject)):
            identity = id(value)
            if identity in seen_direct:
                continue
            seen_direct.add(identity)
        if isinstance(value, DictionaryObject):
            keys = {str(key) for key in value.keys()}
            if "/OpenAction" in keys:
                action = value.get("/OpenAction")
                if isinstance(action, IndirectObject):
                    action = action.get_object()
                if isinstance(action, DictionaryObject) and ({str(key) for key in action.keys()} & JAVASCRIPT_KEYS or str(action.get("/S", "")) == "/JavaScript"):
                    raise _PolicyViolation("pdf_javascript_detected")
                raise _PolicyViolation("pdf_unsafe_action_detected")
            if keys & JAVASCRIPT_KEYS:
                raise _PolicyViolation("pdf_javascript_detected")
            if keys & EMBEDDED_KEYS or str(value.get("/Type", "")) == "/Filespec" or str(value.get("/Subtype", "")) == "/FileAttachment":
                raise _PolicyViolation("pdf_embedded_file_detected")
            if keys & ACTIVE_CONTENT_KEYS:
                raise _PolicyViolation("pdf_active_content_detected")
            if keys & UNSAFE_ACTION_KEYS or str(value.get("/S", "")) in UNSAFE_ACTION_TYPES:
                raise _PolicyViolation("pdf_unsafe_action_detected")
            pending.extend((child, depth + 1) for child in value.values())
        elif isinstance(value, ArrayObject):
            pending.extend((child, depth + 1) for child in value)
    return count


def validate_pdf(source: BinaryIO, *, max_pages: int, max_objects: int, max_depth: int) -> PdfValidationResult:
    try:
        source.seek(0)
        if source.read(5) != b"%PDF-":
            return PdfValidationResult(False, "pdf_malformed")
        source.seek(0, 2)
        size = source.tell()
        source.seek(max(0, size - 65_536))
        tail = source.read()
        eof = tail.rfind(b"%%EOF")
        if eof < 0 or tail[eof + 5:].strip():
            return PdfValidationResult(False, "pdf_malformed")
        source.seek(0)
        reader = PdfReader(source, strict=True)
        if reader.is_encrypted:
            return PdfValidationResult(False, "pdf_encrypted")
        root = reader.trailer.get("/Root")
        if root is None:
            return PdfValidationResult(False, "pdf_malformed")
        catalogue = root.get_object() if isinstance(root, IndirectObject) else root
        if not isinstance(catalogue, DictionaryObject) or str(catalogue.get("/Type", "")) != "/Catalog":
            return PdfValidationResult(False, "pdf_malformed")
        page_count = len(reader.pages)
        if page_count < 1:
            return PdfValidationResult(False, "pdf_malformed")
        if page_count > max_pages:
            return PdfValidationResult(False, "pdf_page_limit_exceeded", page_count=page_count)
        object_count = _inspect_graph(root, max_objects=max_objects, max_depth=max_depth)
        return PdfValidationResult(True, "pdf_structure_valid", page_count, object_count)
    except _PolicyViolation as exc:
        return PdfValidationResult(False, exc.reason_code)
    except (PdfReadError, OSError, ValueError, TypeError, KeyError, RecursionError):
        return PdfValidationResult(False, "pdf_malformed")
    finally:
        source.seek(0)
