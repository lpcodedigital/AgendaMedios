"""Consultas de solo lectura de Pagos: búsqueda, filtros y paginación.

El listado filtra exclusivamente por los valores históricos guardados en el
pago (snapshot) y por sus propios datos; nunca por los valores actuales del
Directorio. Ningún selector emite auditoría: esa responsabilidad pertenece a
las vistas.
"""

from datetime import date

from django.core.paginator import Paginator
from django.db.models import Q

from .models import Payment, PaymentEvidence

PAGE_SIZE = 25


def _as_int(value):
    """Devuelve un entero o ``None`` si el valor no es numérico."""
    if isinstance(value, int):
        return value
    if value is None:
        return None
    try:
        return int(str(value).strip())
    except TypeError, ValueError:
        return None


def _as_date(value):
    """Devuelve una fecha ISO o ``None`` si el valor no es válido."""
    if isinstance(value, date):
        return value
    if not value:
        return None
    try:
        return date.fromisoformat(str(value).strip())
    except TypeError, ValueError:
        return None


def filter_payments(
    *,
    q="",
    name="",
    medium="",
    period_year="",
    period_month="",
    deposit_date="",
    created_by="",
):
    """Devuelve pagos filtrados por búsqueda general y filtros combinables.

    El nombre y el medio se comparan contra el snapshot histórico. El periodo
    se filtra por año y mes por separado y la fecha de depósito de forma exacta.
    Los valores inválidos se ignoran para no romper el listado.
    """
    payments = Payment.objects.select_related(
        "directory_entry",
        "created_by",
        "updated_by",
    ).order_by("-deposit_date", "-id")

    if q:
        payments = payments.filter(
            Q(recipient_folio__icontains=q)
            | Q(recipient_name__icontains=q)
            | Q(recipient_medium__icontains=q)
            | Q(notes__icontains=q)
        )
    if name:
        payments = payments.filter(recipient_name__icontains=name)
    if medium:
        payments = payments.filter(recipient_medium__icontains=medium)

    year = _as_int(period_year)
    if year is not None:
        payments = payments.filter(period_year=year)

    month = _as_int(period_month)
    if month is not None:
        payments = payments.filter(period_month=month)

    deposited_on = _as_date(deposit_date)
    if deposited_on is not None:
        payments = payments.filter(deposit_date=deposited_on)

    if created_by:
        payments = payments.filter(created_by__username__icontains=created_by)

    return payments


def paginate_payments(payments, page_number, *, per_page=PAGE_SIZE):
    """Pagina el listado; una página inválida cae en la primera."""
    paginator = Paginator(payments, per_page)
    return paginator.get_page(page_number)


def get_payment_detail(payment_id):
    """Recupera un pago con evidencias y trazabilidad para el detalle."""
    return (
        Payment.objects.select_related(
            "directory_entry",
            "created_by",
            "updated_by",
        )
        .prefetch_related("evidence_files")
        .filter(pk=payment_id)
        .first()
    )


def get_payment_evidence(evidence_id):
    """Recupera una evidencia con su pago para la descarga autenticada."""
    return PaymentEvidence.objects.select_related("payment").filter(pk=evidence_id).first()
