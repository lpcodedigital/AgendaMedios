"""Métricas de solo lectura del Dashboard (cambio auxiliar fuera de roadmap).

El cálculo se basa en los campos de periodo del pago (``period_year`` y
``period_month``), que ya están indexados y son coherentes con los filtros del
listado. No emite auditoría: la consulta del tablero no es una operación de
negocio.
"""

from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone

from apps.directory.models import DirectoryEntry
from apps.payments.models import Payment

MONTH_LABELS = (
    "Ene",
    "Feb",
    "Mar",
    "Abr",
    "May",
    "Jun",
    "Jul",
    "Ago",
    "Sep",
    "Oct",
    "Nov",
    "Dic",
)


def build_dashboard_context(user, today=None):
    """Devuelve los indicadores y series mensuales del año en curso.

    ``user`` se recibe para mantener la firma lista para futuras restricciones
    por rol; hoy todas las métricas son las mismas para cualquier usuario con
    acceso a los módulos correspondientes.
    """
    current = today or timezone.localdate()
    year = current.year
    month = current.month

    reporters_count = DirectoryEntry.objects.filter(kind=DirectoryEntry.Kind.REPORTERO).count()
    media_count = DirectoryEntry.objects.filter(kind=DirectoryEntry.Kind.MEDIO).count()
    payments_count = Payment.objects.count()

    rows = (
        Payment.objects.filter(period_year=year)
        .values("period_month")
        .annotate(total=Sum("amount"), count=Count("id"))
    )

    monthly_amounts = {index: Decimal("0") for index in range(1, 13)}
    monthly_counts = {index: 0 for index in range(1, 13)}
    for row in rows:
        period_month = row["period_month"]
        monthly_amounts[period_month] = row["total"] or Decimal("0")
        monthly_counts[period_month] = row["count"]

    year_amount = sum(monthly_amounts.values(), Decimal("0"))

    return {
        "current_year": year,
        "current_month": month,
        "reporters_count": reporters_count,
        "media_count": media_count,
        "payments_count": payments_count,
        "year_amount": year_amount,
        "month_amount": monthly_amounts[month],
        "month_payments_count": monthly_counts[month],
        "dashboard_data": {
            "labels": list(MONTH_LABELS),
            "monthly_amounts": [float(monthly_amounts[index]) for index in range(1, 13)],
            "monthly_counts": [monthly_counts[index] for index in range(1, 13)],
        },
    }
