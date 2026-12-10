"""Pruebas de contraseñas, validadores y restablecimiento administrativo."""

import pytest
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.test import Client
from django.urls import reverse

from apps.accounts import roles
from apps.accounts.password_services import (
    PasswordResetError,
    generate_temporary_password,
    reset_user_password,
)
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
NEW_PASSWORD = "Nueva-Clave-2026-Segura"
CHANGE_URL = reverse("accounts:password_change")
HOME_URL = reverse("accounts:home")
LOGIN_URL = reverse("accounts:login")


def _reset_url(user):
    return reverse("accounts:password_reset", args=[user.pk])


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _grant_admin(user):
    roles.set_user_role(user, roles.ADMINISTRADOR)


def _set_profile(user, **fields):
    profile = user.profile
    for name, value in fields.items():
        setattr(profile, name, value)
    profile.save(update_fields=[*fields, "updated_at"])
    return profile


def _event_text(event):
    return " ".join(
        [
            str(event.actor_id or ""),
            event.action,
            event.module,
            event.result,
            event.target_type,
            event.target_id,
            event.description,
        ]
    )


def test_native_password_validators_are_configured():
    validators = settings.AUTH_PASSWORD_VALIDATORS
    names = [validator["NAME"] for validator in validators]

    assert names == [
        "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "django.contrib.auth.password_validation.MinimumLengthValidator",
        "django.contrib.auth.password_validation.CommonPasswordValidator",
        "django.contrib.auth.password_validation.NumericPasswordValidator",
    ]
    minimum = validators[1]
    assert minimum["OPTIONS"]["min_length"] == 12


def test_password_change_screen_is_available(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)

    response = client.get(CHANGE_URL)

    assert response.status_code == 200
    assert "Cambiar contraseña" in response.content.decode()


def test_password_change_keeps_the_current_session_and_replaces_credentials(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)

    response = client.post(
        CHANGE_URL,
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )

    assert response.status_code == 302
    assert response["Location"] == HOME_URL
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)
    assert not user.check_password(PASSWORD)
    assert client.session["_auth_user_id"] == str(user.pk)
    assert client.get(HOME_URL).status_code == 200


def test_password_change_clears_the_mandatory_change_flag(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)
    _set_profile(user, must_change_password=True)
    assert client.get(HOME_URL).status_code == 302

    response = client.post(
        CHANGE_URL,
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )

    assert response.status_code == 302
    user.profile.refresh_from_db()
    assert user.profile.must_change_password is False
    assert client.get(HOME_URL).status_code == 200


def test_password_change_rejects_an_incorrect_current_password(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)

    response = client.post(
        CHANGE_URL,
        {
            "old_password": "incorrecta",
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )

    assert response.status_code == 200
    user.refresh_from_db()
    assert user.check_password(PASSWORD)
    assert not user.check_password(NEW_PASSWORD)
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.CHANGE_PASSWORD,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.actor == user
    assert event.target_id == str(user.pk)


def test_password_change_rejects_weak_passwords(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)

    for weak_password in ("corta", "12345678901234"):
        response = client.post(
            CHANGE_URL,
            {
                "old_password": PASSWORD,
                "new_password1": weak_password,
                "new_password2": weak_password,
            },
        )
        assert response.status_code == 200

    user.refresh_from_db()
    assert user.check_password(PASSWORD)
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.CHANGE_PASSWORD,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 2
    )


def test_password_change_audits_success_without_credentials(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)

    client.post(
        CHANGE_URL,
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.CHANGE_PASSWORD,
        result=AuditEvent.Result.SUCCESS,
    )
    assert event.actor == user
    assert event.target_id == str(user.pk)
    assert PASSWORD not in _event_text(event)
    assert NEW_PASSWORD not in _event_text(event)


def test_password_change_invalidates_other_sessions(client, make_user):
    user = make_user(password=PASSWORD)
    other_client = Client()
    _login(other_client, user)
    _login(client, user)

    client.post(
        CHANGE_URL,
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )

    response = other_client.get(HOME_URL)

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)


def test_generated_temporary_password_meets_the_active_validators(make_user):
    user = make_user()

    temporary_password = generate_temporary_password(user)

    validate_password(temporary_password, user=user)
    assert len(temporary_password) >= 12


def test_reset_user_password_requires_an_active_target(make_user):
    admin = make_user()
    target = make_user(password=PASSWORD, is_active=False)

    with pytest.raises(PasswordResetError):
        reset_user_password(target_user=target, actor=admin)

    target.refresh_from_db()
    assert target.check_password(PASSWORD)


def test_reset_user_password_rejects_self_reset(make_user):
    admin = make_user(password=PASSWORD)

    with pytest.raises(PasswordResetError):
        reset_user_password(target_user=admin, actor=admin)

    admin.refresh_from_db()
    assert admin.check_password(PASSWORD)


def test_reset_user_password_sets_mandatory_change_and_audits(make_user):
    admin = make_user()
    target = make_user(password=PASSWORD)

    temporary_password = reset_user_password(target_user=target, actor=admin)

    target.refresh_from_db()
    target.profile.refresh_from_db()
    assert target.check_password(temporary_password)
    assert not target.check_password(PASSWORD)
    assert target.profile.must_change_password is True

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.RESET_PASSWORD,
        result=AuditEvent.Result.SUCCESS,
    )
    assert event.actor == admin
    assert event.target_type == "user"
    assert event.target_id == str(target.pk)
    assert temporary_password not in _event_text(event)


def test_reset_user_password_invalidates_old_password_and_sessions(make_user):
    admin = make_user()
    target = make_user(password=PASSWORD)
    target_client = Client()
    _login(target_client, target)

    temporary_password = reset_user_password(target_user=target, actor=admin)

    response = target_client.get(HOME_URL)
    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)

    assert target_client.login(username=target.username, password=PASSWORD) is False
    assert target_client.login(username=target.username, password=temporary_password) is True
    response = target_client.get(HOME_URL)
    assert response.status_code == 302
    assert response["Location"] == CHANGE_URL


def test_password_reset_view_shows_the_temporary_password_once(client, make_user):
    admin = make_user()
    _grant_admin(admin)
    target = make_user(password=PASSWORD)
    _login(client, admin)

    response = client.post(_reset_url(target))

    assert response.status_code == 200
    temporary_password = response.context["temporary_password"]
    content = response.content.decode()
    assert temporary_password in content
    assert "no-store" in response["Cache-Control"]
    assert "Location" not in response
    assert all(temporary_password not in str(value) for value in client.session.values())

    target.refresh_from_db()
    target.profile.refresh_from_db()
    assert target.check_password(temporary_password)
    assert target.profile.must_change_password is True

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.RESET_PASSWORD,
        result=AuditEvent.Result.SUCCESS,
    )
    assert event.actor == admin
    assert temporary_password not in _event_text(event)

    follow_up = client.get(_reset_url(target))
    assert follow_up.status_code == 405
    assert temporary_password not in follow_up.content.decode()


def test_password_reset_view_does_not_log_the_temporary_password(caplog, client, make_user):
    admin = make_user()
    _grant_admin(admin)
    target = make_user(password=PASSWORD)
    _login(client, admin)

    with caplog.at_level("DEBUG"):
        response = client.post(_reset_url(target))

    temporary_password = response.context["temporary_password"]
    assert temporary_password not in caplog.text


def test_password_reset_view_requires_the_manage_users_permission(client, make_user):
    editor = make_user()
    roles.set_user_role(editor, roles.EDITOR)
    target = make_user(password=PASSWORD)
    _login(client, editor)

    response = client.post(_reset_url(target))

    assert response.status_code == 403
    target.refresh_from_db()
    assert target.check_password(PASSWORD)
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.RESET_PASSWORD,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.actor == editor


def test_password_reset_view_requires_post(client, make_user):
    admin = make_user()
    _grant_admin(admin)
    target = make_user()
    _login(client, admin)

    response = client.get(_reset_url(target))

    assert response.status_code == 405


def test_password_reset_view_rejects_an_inactive_target(client, make_user):
    admin = make_user()
    _grant_admin(admin)
    target = make_user(password=PASSWORD, is_active=False)
    _login(client, admin)

    response = client.post(_reset_url(target))

    assert response.status_code == 302
    target.refresh_from_db()
    assert target.check_password(PASSWORD)
    target.profile.refresh_from_db()
    assert target.profile.must_change_password is False
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.RESET_PASSWORD,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.actor == admin


def test_password_reset_view_rejects_a_missing_target(client, make_user):
    admin = make_user()
    _grant_admin(admin)
    _login(client, admin)

    response = client.post(reverse("accounts:password_reset", args=[999999]))

    assert response.status_code == 404
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.RESET_PASSWORD,
        result=AuditEvent.Result.FAILURE,
    ).exists()


def test_anonymous_user_cannot_reset_a_password(client, make_user):
    target = make_user(password=PASSWORD)

    response = client.post(_reset_url(target))

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)
    target.refresh_from_db()
    assert target.check_password(PASSWORD)
