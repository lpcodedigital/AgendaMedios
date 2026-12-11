"""Validación de contenido y ciclo de vida de las evidencias de Pagos.

La validación no confía en la extensión ni en el ``content_type`` declarado por
el cliente: las imágenes se abren con Pillow limitando los formatos aceptados y
los PDF se comprueban por firma. Los errores se agrupan bajo el campo
``evidence_files`` para que los formularios puedan mostrarlos junto al campo
múltiple.

El módulo también expone utilidades para eliminar archivos físicos. Los
servicios son responsables de invocarlas después del commit o al revertir una
transacción; ninguna operación de base de datos se realiza aquí.
"""

import logging
import os
import re
import warnings
from dataclasses import dataclass
from pathlib import Path

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from .models import ALLOWED_EVIDENCE_EXTENSIONS, PaymentEvidence

logger = logging.getLogger(__name__)

MAX_EVIDENCE_FILES = 10
MAX_EVIDENCE_SIZE = 15 * 1024 * 1024
EVIDENCE_FIELD = "evidence_files"

PDF_SIGNATURE = b"%PDF-"

_IMAGE_EXTENSION_FORMATS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG"}
_IMAGE_FORMATS = ("JPEG", "PNG")
_FORMAT_CONTENT_TYPES = {
    "JPEG": PaymentEvidence.ContentType.JPEG.value,
    "PNG": PaymentEvidence.ContentType.PNG.value,
}
_DECLARED_ALIASES = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
    "image/x-png": "image/png",
}
_OPAQUE_DECLARED_TYPES = {"", "application/octet-stream"}


@dataclass(frozen=True)
class ValidatedEvidence:
    """Archivo validado listo para asociarse a un pago."""

    upload: object
    original_name: str
    content_type: str
    size: int


def sanitize_original_name(name):
    """Devuelve un nombre apto para mostrar y descargar, nunca una ruta.

    Se descarta cualquier componente de directorio, los caracteres de control
    y se limita la longitud. La ruta física la genera el modelo con un UUID.
    """
    raw = str(name or "").replace("\\", "/")
    base = os.path.basename(raw).strip()
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    base = base.replace("/", "_")

    if base in {"", ".", ".."}:
        return "evidencia"

    stem, suffix = os.path.splitext(base)
    suffix = re.sub(r"[^A-Za-z0-9.]+", "", suffix)[:20]
    stem = stem[: 255 - len(suffix)] or "evidencia"
    return f"{stem}{suffix}"


def _extension(name):
    return Path(str(name or "")).suffix.lower().lstrip(".")


def _rewind(upload):
    try:
        upload.seek(0)
    except AttributeError, OSError, ValueError:
        logger.warning("No se pudo rebobinar una evidencia para su validación.")


def _declared_content_type(upload):
    declared = (getattr(upload, "content_type", "") or "").split(";", 1)[0]
    declared = declared.strip().lower()
    return _DECLARED_ALIASES.get(declared, declared)


def _validate_size(upload):
    size = getattr(upload, "size", None)
    if not isinstance(size, int) or size <= 0:
        raise ValidationError("El archivo está vacío o no es válido.")
    if size > MAX_EVIDENCE_SIZE:
        limit_mb = MAX_EVIDENCE_SIZE // (1024 * 1024)
        raise ValidationError(f"El archivo supera el máximo de {limit_mb} MB.")
    return size


def _validate_declared_content_type(upload, canonical):
    declared = _declared_content_type(upload)
    if declared not in _OPAQUE_DECLARED_TYPES and declared != canonical:
        raise ValidationError("El tipo declarado del archivo no coincide con su contenido real.")


def _validate_image(upload, extension):
    expected_format = _IMAGE_EXTENSION_FORMATS[extension]
    detected_format = None

    try:
        upload.seek(0)
        with warnings.catch_warnings():
            # Pillow documenta tratar la advertencia como error para no
            # desactivar MAX_IMAGE_PIXELS ni aceptar bombas de descompresión.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(upload, formats=_IMAGE_FORMATS) as image:
                detected_format = image.format
                image.verify()

            # ``verify()`` comprueba la integridad sin decodificar; una segunda
            # apertura con ``load()`` detecta imágenes truncadas.
            upload.seek(0)
            with Image.open(upload, formats=_IMAGE_FORMATS) as image:
                image.load()
    except Image.DecompressionBombWarning, Image.DecompressionBombError:
        raise ValidationError("La imagen excede el tamaño de píxeles permitido.") from None
    except UnidentifiedImageError, OSError, SyntaxError, ValueError, EOFError:
        raise ValidationError("La imagen está dañada o no es válida.") from None
    finally:
        _rewind(upload)

    if detected_format != expected_format:
        raise ValidationError("La extensión no coincide con el contenido real de la imagen.")
    return _FORMAT_CONTENT_TYPES[expected_format]


def _validate_pdf(upload, extension):
    if extension != "pdf":
        raise ValidationError("La extensión no corresponde a un PDF.")
    upload.seek(0)
    signature = upload.read(len(PDF_SIGNATURE))
    _rewind(upload)
    if signature != PDF_SIGNATURE:
        raise ValidationError("El archivo no es un PDF válido.")
    return PaymentEvidence.ContentType.PDF.value


def validate_evidence_file(upload):
    """Valida un archivo y devuelve sus datos canónicos.

    Rechaza vacíos, tamaños fuera de rango, extensiones no permitidas, imágenes
    corruptas o truncadas, PDF sin firma y tipos declarados que no corresponden
    con el contenido real.
    """
    if upload is None:
        raise ValidationError("No se recibió ningún archivo.")

    original_name = sanitize_original_name(getattr(upload, "name", ""))
    extension = _extension(getattr(upload, "name", ""))
    if extension not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise ValidationError("Formato no permitido. Use JPG, PNG o PDF.")

    size = _validate_size(upload)
    if extension in _IMAGE_EXTENSION_FORMATS:
        content_type = _validate_image(upload, extension)
    elif extension == "pdf":
        content_type = _validate_pdf(upload, extension)
    else:
        raise ValidationError("Formato no permitido. Use JPG, PNG o PDF.")

    _validate_declared_content_type(upload, content_type)
    return ValidatedEvidence(
        upload=upload,
        original_name=original_name,
        content_type=content_type,
        size=size,
    )


def _as_upload_list(files):
    if files is None:
        return []
    if isinstance(files, (list, tuple)):
        return list(files)
    return [files]


def validate_evidence_files(files, *, existing_count=0):
    """Valida una carga múltiple respetando el máximo total por pago.

    ``existing_count`` representa las evidencias que ya conserva el pago y que
    no se están eliminando. El límite de 10 aplica a la suma de existentes y
    nuevas.
    """
    uploads = _as_upload_list(files)
    if existing_count < 0:
        existing_count = 0

    if existing_count + len(uploads) > MAX_EVIDENCE_FILES:
        raise ValidationError(
            {EVIDENCE_FIELD: [f"Un pago admite como máximo {MAX_EVIDENCE_FILES} evidencias."]}
        )

    validated = []
    errors = []
    for upload in uploads:
        try:
            validated.append(validate_evidence_file(upload))
        except ValidationError as error:
            name = sanitize_original_name(getattr(upload, "name", ""))
            errors.extend(f"{name}: {message}" for message in error.messages)

    if errors:
        raise ValidationError({EVIDENCE_FIELD: errors})
    return validated


def delete_stored_file(storage, name):
    """Elimina un archivo físico; devuelve ``False`` si el borrado falla."""
    if not name:
        return True
    try:
        storage.delete(name)
    except Exception:  # noqa: BLE001 - el fallo se informa como advertencia.
        logger.warning("No se pudo eliminar una evidencia física.")
        return False
    return True


def delete_stored_files(items):
    """Elimina los archivos indicados y devuelve cuántos fallaron.

    ``items`` contiene pares ``(storage, name)``. No se registran rutas ni
    nombres en la auditoría; el llamador solo recibe el conteo de fallos.
    """
    failures = 0
    for storage, name in items:
        if not delete_stored_file(storage, name):
            failures += 1
    return failures
