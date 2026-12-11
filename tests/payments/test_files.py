"""Pruebas de validación de contenido de evidencias de Pagos."""

from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.payments.files import (
    MAX_EVIDENCE_FILES,
    MAX_EVIDENCE_SIZE,
    delete_stored_file,
    sanitize_original_name,
    validate_evidence_file,
    validate_evidence_files,
)

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def image_bytes(image_format="JPEG", size=(8, 8), color="red"):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format=image_format)
    return buffer.getvalue()


def upload(name, content, content_type="application/octet-stream"):
    return SimpleUploadedFile(name, content, content_type=content_type)


def pdf_upload(name="comprobante.pdf"):
    return upload(name, PDF_BYTES, "application/pdf")


@pytest.mark.parametrize(
    ("name", "content", "declared", "expected"),
    [
        ("foto.jpg", image_bytes("JPEG"), "image/jpeg", "image/jpeg"),
        ("foto.jpeg", image_bytes("JPEG"), "image/jpeg", "image/jpeg"),
        ("foto.png", image_bytes("PNG"), "image/png", "image/png"),
        ("foto.pdf", PDF_BYTES, "application/pdf", "application/pdf"),
    ],
)
def test_valid_files_are_canonicalized(name, content, declared, expected):
    validated = validate_evidence_file(upload(name, content, declared))

    assert validated.content_type == expected
    assert validated.original_name == name
    assert validated.size == len(content)


def test_declared_type_mismatch_is_rejected():
    file = upload("foto.png", image_bytes("PNG"), "image/jpeg")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_fake_extension_is_rejected_by_real_content():
    file = upload("foto.png", image_bytes("JPEG"), "image/png")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_corrupt_image_is_rejected():
    file = upload("foto.jpg", b"esto no es una imagen", "image/jpeg")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_truncated_image_is_rejected():
    content = image_bytes("PNG", size=(64, 64))
    file = upload("foto.png", content[: len(content) // 2], "image/png")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_pdf_requires_signature():
    file = upload("foto.pdf", b"contenido sin firma", "application/pdf")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_pdf_extension_is_required():
    file = upload("foto.txt", PDF_BYTES, "application/pdf")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_empty_file_is_rejected():
    file = upload("vacio.pdf", b"", "application/pdf")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_oversized_file_is_rejected():
    file = upload("grande.pdf", b"\0" * (MAX_EVIDENCE_SIZE + 1), "application/pdf")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_decompression_bomb_warning_is_an_error(monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1)
    file = upload("bomba.png", image_bytes("PNG", size=(16, 16)), "image/png")

    with pytest.raises(ValidationError):
        validate_evidence_file(file)


def test_original_name_is_sanitized():
    file = upload("../../etc/../passwd.jpg", image_bytes("JPEG"), "image/jpeg")

    validated = validate_evidence_file(file)

    assert validated.original_name == "passwd.jpg"


def test_multiple_upload_accepts_the_limit():
    files = [pdf_upload(f"evidencia-{index}.pdf") for index in range(MAX_EVIDENCE_FILES)]

    validated = validate_evidence_files(files)

    assert len(validated) == MAX_EVIDENCE_FILES


def test_multiple_upload_counts_existing_evidence():
    files = [pdf_upload(f"evidencia-{index}.pdf") for index in range(MAX_EVIDENCE_FILES)]

    with pytest.raises(ValidationError):
        validate_evidence_files(files, existing_count=1)


def test_missing_file_is_rejected():
    with pytest.raises(ValidationError):
        validate_evidence_file(None)


def test_blank_name_uses_a_safe_default():
    assert sanitize_original_name("") == "evidencia"
    assert sanitize_original_name("../..") == "evidencia"


def test_single_upload_is_accepted_without_a_list():
    validated = validate_evidence_files(pdf_upload("unico.pdf"))

    assert len(validated) == 1


def test_none_upload_is_an_empty_list():
    assert validate_evidence_files(None) == []


def test_negative_existing_count_is_ignored():
    validated = validate_evidence_files([pdf_upload()], existing_count=-3)

    assert len(validated) == 1


def test_deleting_an_empty_name_is_a_noop():
    assert delete_stored_file(object(), "") is True


def test_multiple_upload_reports_each_invalid_file():
    files = [
        pdf_upload("valido.pdf"),
        upload("falso.pdf", b"sin firma", "application/pdf"),
    ]

    with pytest.raises(ValidationError) as excinfo:
        validate_evidence_files(files)

    assert "falso.pdf" in str(excinfo.value)
