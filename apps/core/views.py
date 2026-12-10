"""Vistas técnicas de AgendaMedios."""

from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def health(request):
    """Devuelve un estado mínimo sin información sensible."""
    return JsonResponse({"status": "ok"})
