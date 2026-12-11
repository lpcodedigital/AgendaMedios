"""Consultas de solo lectura del Directorio: búsqueda, filtros y paginación.

Las consultas del listado no cargan contactos ni cuentas; el detalle sí los
precarga para evitar consultas N+1. Ningún selector emite auditoría: esa
responsabilidad pertenece a las vistas.
"""

from django.core.paginator import Paginator
from django.db.models import Q

from .models import DirectoryEntry

PAGE_SIZE = 25


def filter_entries(
    *,
    q="",
    name="",
    medium="",
    municipality="",
    responsible="",
    medium_type="",
    folio="",
):
    """Devuelve registros filtrados por búsqueda general y filtros combinables."""
    entries = DirectoryEntry.objects.select_related(
        "municipality",
        "created_by",
        "updated_by",
    ).order_by("name", "folio")

    if q:
        entries = entries.filter(
            Q(name__icontains=q)
            | Q(medium__icontains=q)
            | Q(responsible__icontains=q)
            | Q(folio__icontains=q)
        )
    if name:
        entries = entries.filter(name__icontains=name)
    if medium:
        entries = entries.filter(medium__icontains=medium)
    if municipality:
        try:
            municipality_id = int(municipality)
        except TypeError, ValueError:
            municipality_id = None
        if municipality_id is not None:
            entries = entries.filter(municipality_id=municipality_id)
    if responsible:
        entries = entries.filter(responsible__icontains=responsible)
    if medium_type:
        entries = entries.filter(medium_type__icontains=medium_type)
    if folio:
        entries = entries.filter(folio__icontains=folio)

    return entries


def paginate_entries(entries, page_number, *, per_page=PAGE_SIZE):
    """Pagina el listado; una página inválida cae en la primera."""
    paginator = Paginator(entries, per_page)
    return paginator.get_page(page_number)


def get_entry_detail(entry_id):
    """Recupera un registro con sus relaciones para la vista de detalle."""
    return (
        DirectoryEntry.objects.select_related(
            "municipality",
            "created_by",
            "updated_by",
        )
        .prefetch_related("contacts", "bank_accounts")
        .filter(pk=entry_id)
        .first()
    )
