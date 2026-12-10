"""Pruebas del modelo de perfil de usuario."""

import pytest
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from apps.accounts.models import UserProfile


@pytest.mark.django_db
def test_creating_a_user_creates_its_profile(make_user):
    user = make_user()

    assert UserProfile.objects.filter(user=user).count() == 1
    assert isinstance(user.profile, UserProfile)
    assert user.profile.must_change_password is False
    assert user.profile.session_version == 0
    assert user.profile.created_at is not None
    assert user.profile.updated_at is not None
    assert user.profile.deactivated_at is None


@pytest.mark.django_db
def test_profile_relation_is_one_to_one(make_user):
    user = make_user()

    with pytest.raises(IntegrityError), transaction.atomic():
        UserProfile.objects.create(user=user)


@pytest.mark.django_db
def test_profile_records_its_actors_and_deactivation(make_user):
    actor = make_user()
    target = make_user()
    profile = target.profile
    profile.created_by = actor
    profile.updated_by = actor
    profile.deactivated_by = actor
    profile.deactivated_at = timezone.now()

    profile.save()
    profile.refresh_from_db()

    assert profile.created_by == actor
    assert profile.updated_by == actor
    assert profile.deactivated_by == actor
    assert profile.deactivated_at is not None


@pytest.mark.django_db
def test_profile_actors_are_protected_from_deletion(make_user):
    actor = make_user()
    target = make_user()
    profile = target.profile
    profile.created_by = actor
    profile.save()

    with pytest.raises(ProtectedError):
        actor.delete()


@pytest.mark.django_db
def test_deleting_a_user_deletes_its_profile(make_user):
    user = make_user()
    profile_id = user.profile.pk

    user.delete()

    assert not UserProfile.objects.filter(pk=profile_id).exists()


@pytest.mark.django_db
def test_manage_users_permission_is_created():
    permission = Permission.objects.get(
        content_type__app_label="accounts",
        codename="manage_users",
    )

    assert permission.name == "Puede administrar usuarios"


@pytest.mark.django_db
def test_profile_string_representation(make_user):
    user = make_user(username="ana")

    assert str(user.profile) == "Perfil de ana"
