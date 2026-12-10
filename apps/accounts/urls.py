"""Rutas de autenticación y área autenticada."""

from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import password_views, views
from .forms import LoginForm

app_name = "accounts"

urlpatterns = [
    path(
        "login/",
        login_not_required(
            LoginView.as_view(
                template_name="accounts/login.html",
                authentication_form=LoginForm,
                redirect_authenticated_user=True,
            )
        ),
        name="login",
    ),
    path("logout/", LogoutView.as_view(next_page="accounts:login"), name="logout"),
    path("", views.home, name="home"),
    path("password-change/", password_views.password_change, name="password_change"),
    path(
        "users/<int:user_id>/password-reset/",
        password_views.password_reset,
        name="password_reset",
    ),
]
