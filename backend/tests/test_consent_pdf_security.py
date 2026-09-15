from io import BytesIO

import pytest
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

from app.services.malware_scanner import ClamAVScanner, DeterministicMalwareScanner, StructuralOnlyScanner
from app.services.pdf_security import validate_pdf


def pdf_bytes(mutator=None, *, pages=1, encrypted=False) -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    if mutator:
        mutator(writer)
    if encrypted:
        writer.encrypt("secret")
    writer.write(output)
    return output.getvalue()


def validate(value: bytes, **limits):
    return validate_pdf(BytesIO(value), max_pages=limits.get("max_pages", 20), max_objects=limits.get("max_objects", 500), max_depth=limits.get("max_depth", 20))


def test_clean_static_pdf_is_accepted():
    result = validate(pdf_bytes())
    assert result.safe and result.reason_code == "pdf_structure_valid" and result.page_count == 1


@pytest.mark.parametrize("value", [
    b"not a pdf",
    b"prefix" + pdf_bytes(),
    pdf_bytes()[:-8],
    pdf_bytes() + b"PK\x03\x04polyglot",
])
def test_malformed_truncated_and_polyglot_documents_are_rejected(value):
    assert validate(value).reason_code == "pdf_malformed"


def test_encrypted_pdf_is_rejected():
    assert validate(pdf_bytes(encrypted=True)).reason_code == "pdf_encrypted"


def test_page_and_object_limits_fail_closed():
    assert validate(pdf_bytes(pages=2), max_pages=1).reason_code == "pdf_page_limit_exceeded"
    assert validate(pdf_bytes(), max_objects=1).reason_code == "pdf_object_limit_exceeded"


def test_traversal_depth_limit_and_cycles_are_bounded():
    def deep(writer):
        value = ArrayObject()
        root = value
        for _ in range(8):
            child = ArrayObject()
            value.append(child)
            value = child
        writer.root_object[NameObject("/CustomNestedData")] = root
    assert validate(pdf_bytes(deep), max_depth=3).reason_code == "pdf_object_limit_exceeded"


@pytest.mark.parametrize(("mutator", "reason"), [
    (lambda writer: writer.root_object.update({NameObject("/OpenAction"): DictionaryObject({NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject("app.alert('x')")})}), "pdf_javascript_detected"),
    (lambda writer: writer.root_object.update({NameObject("/OpenAction"): DictionaryObject({NameObject("/S"): NameObject("/URI"), NameObject("/URI"): TextStringObject("https://example.invalid")})}), "pdf_unsafe_action_detected"),
    (lambda writer: writer.root_object.update({NameObject("/AA"): DictionaryObject()}), "pdf_unsafe_action_detected"),
    (lambda writer: writer.root_object.update({NameObject("/RichMedia"): DictionaryObject()}), "pdf_active_content_detected"),
    (lambda writer: writer.root_object.update({NameObject("/AcroForm"): DictionaryObject({NameObject("/XFA"): ArrayObject()})}), "pdf_active_content_detected"),
])
def test_active_content_and_actions_are_rejected(mutator, reason):
    assert validate(pdf_bytes(mutator)).reason_code == reason


def test_embedded_files_are_rejected():
    def attach(writer):
        writer.add_attachment("payload.bin", b"payload")
    assert validate(pdf_bytes(attach)).reason_code == "pdf_embedded_file_detected"


def test_scanner_test_double_has_deterministic_bounded_results():
    clean = DeterministicMalwareScanner().scan(BytesIO(b"value"), 5)
    infected = DeterministicMalwareScanner("infected").scan(BytesIO(b"value"), 5)
    failed = DeterministicMalwareScanner("error", "pdf_scan_unavailable").scan(BytesIO(b"value"), 5)
    assert (clean.outcome, clean.reason_code) == ("clean", "security_checks_passed")
    assert (infected.outcome, infected.reason_code) == ("infected", "pdf_malware_detected")
    assert (failed.outcome, failed.reason_code) == ("error", "pdf_scan_unavailable")


def test_structural_only_mode_is_not_reported_as_malware_clean():
    result = StructuralOnlyScanner().scan(BytesIO(b"value"), 5)
    assert (result.outcome, result.reason_code) == ("disabled", "malware_scan_disabled")


def test_unavailable_clamd_fails_closed():
    result = ClamAVScanner("127.0.0.1", 1, .05, .05, 1024).scan(BytesIO(b"value"), 5)
    assert result.outcome == "error"
    assert result.reason_code in {"pdf_scan_unavailable", "pdf_scan_failed"}
