"""Rutas de Pagos: listado, detalle y descarga autenticada de evidencias."""

from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("", views.payment_list, name="list"),
    path("evidence/<int:evidence_id>/", views.payment_evidence, name="evidence"),
    path("<int:payment_id>/", views.payment_detail, name="detail"),
]
