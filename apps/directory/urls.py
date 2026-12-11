"""Rutas del Directorio: consulta, alta y edición."""

from django.urls import path

from . import views

app_name = "directory"

urlpatterns = [
    path("", views.entry_list, name="list"),
    path("new/", views.entry_create, name="create"),
    path("<int:entry_id>/", views.entry_detail, name="detail"),
    path("<int:entry_id>/edit/", views.entry_edit, name="edit"),
]
