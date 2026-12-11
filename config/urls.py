"""Rutas raíz de AgendaMedios."""

from django.urls import include, path
from django.views.generic import RedirectView

from apps.core.views import health

urlpatterns = [
    path("health/", health, name="health"),
    path("accounts/", include("apps.accounts.urls")),
    path("audit/", include("apps.audit.urls")),
    path("directory/", include("apps.directory.urls")),
    path("payments/", include("apps.payments.urls")),
    path(
        "",
        RedirectView.as_view(pattern_name="accounts:home", permanent=False),
        name="root",
    ),
]
