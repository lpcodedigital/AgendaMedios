"""Rutas de consulta del Directorio."""

from django.urls import path

from . import views

app_name = "directory"

urlpatterns = [
    path("", views.entry_list, name="list"),
    path("<int:entry_id>/", views.entry_detail, name="detail"),
]
