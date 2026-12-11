"""Pruebas de la advertencia no bloqueante por pagos duplicados."""

from decimal import Decimal

import pytest
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryEntry
from apps.payments.forms import PaymentForm, save_payment_from_form
from apps.payments.models import Payment
from apps.payments.services import (
    DuplicatePaymentWarning,
    create_payment,
    find_duplicate_payment,
    update_payment,
)

pytestmark = pytest.mark.django_db


def payment_data(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry,
        "amount": Decimal("1200.00"),
        "period_year": today.year,
        "period_month": today.month,
        "deposit_date": today,
        "notes": "",
    }
    data.update(overrides)
    return data


def test_find_duplicate_payment_matches_entry_and_period(make_entry, make_payment):
    entry = make_entry()
    existing = make_payment(directory_entry=entry)

    duplicate = find_duplicate_payment(
        directory_entry=entry,
        period_year=existing.period_year,
        period_month=existing.period_month,
    )

    assert duplicate == existing


def test_find_duplicate_payment_ignores_other_periods_and_entries(
    make_entry,
    make_payment,
):
    entry = make_entry()
    existing = make_payment(directory_entry=entry)
    another_period = (
        existing.period_year - 1 if existing.period_month == 1 else existing.period_year
    )
    another_month = 12 if existing.period_month == 1 else existing.period_month - 1

    assert (
        find_duplicate_payment(
            directory_entry=entry,
            period_year=another_period,
            period_month=another_month,
        )
        is None
    )
    assert (
        find_duplicate_payment(
            directory_entry=make_entry(name="Otro"),
            period_year=existing.period_year,
            period_month=existing.period_month,
        )
        is None
    )


def test_find_duplicate_payment_can_exclude_the_payment_itself(make_entry, make_payment):
    entry = make_entry()
    existing = make_payment(directory_entry=entry)

    duplicate = find_duplicate_payment(
        directory_entry=entry,
        period_year=existing.period_year,
        period_month=existing.period_month,
        exclude=existing,
    )

    assert duplicate is None


def test_find_duplicate_payment_requires_persistence():
    assert (
        find_duplicate_payment(
            directory_entry=DirectoryEntry(),
            period_year=2026,
            period_month=1,
        )
        is None
    )
    assert (
        find_duplicate_payment(
            directory_entry=DirectoryEntry(pk=1),
            period_year=None,
            period_month=1,
        )
        is None
    )


def test_create_warns_and_does_not_write_without_confirmation(make_entry, make_payment, admin_user):
    entry = make_entry()
    existing = make_payment(directory_entry=entry)

    with pytest.raises(DuplicatePaymentWarning) as excinfo:
        create_payment(actor=admin_user, data=payment_data(entry))

    assert excinfo.value.duplicate == existing
    assert Payment.objects.filter(directory_entry=entry).count() == 1
    failure = AuditEvent.objects.get(
        action=AuditEvent.Action.CREATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert failure.target_id == str(existing.pk)
    assert not AuditEvent.objects.filter(
        action=AuditEvent.Action.CREATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    ).exists()


def test_create_with_confirmation_persists_a_second_payment(make_entry, make_payment, admin_user):
    entry = make_entry()
    make_payment(directory_entry=entry)

    payment = create_payment(
        actor=admin_user,
        data=payment_data(entry),
        confirm_duplicate=True,
    )

    assert Payment.objects.filter(directory_entry=entry).count() == 2
    assert payment.pk is not None


def test_create_different_period_does_not_warn(make_entry, make_payment, admin_user):
    entry = make_entry()
    existing = make_payment(directory_entry=entry)
    today = timezone.localdate()
    previous_year = today.year - 1 if today.month == 1 else today.year
    previous_month = 12 if today.month == 1 else today.month - 1

    payment = create_payment(
        actor=admin_user,
        data=payment_data(
            entry,
            period_year=previous_year,
            period_month=previous_month,
        ),
    )

    assert payment.pk is not None
    assert payment.pk != existing.pk


@pytest.mark.parametrize("confirm_duplicate", [False, True])
def test_update_excludes_its_own_payment_from_duplicate_check(
    make_payment,
    admin_user,
    confirm_duplicate,
):
    payment = make_payment()

    updated = update_payment(
        actor=admin_user,
        payment=payment,
        data={"amount": Decimal("1800.00")},
        confirm_duplicate=confirm_duplicate,
    )

    assert updated.amount == Decimal("1800.00")


def test_update_warns_when_another_payment_shares_the_period(
    make_entry,
    make_payment,
    admin_user,
):
    entry = make_entry()
    first = make_payment(directory_entry=entry)
    second = make_payment(directory_entry=entry)

    with pytest.raises(DuplicatePaymentWarning) as excinfo:
        update_payment(
            actor=admin_user,
            payment=first,
            data={"amount": Decimal("2000.00")},
        )

    assert excinfo.value.duplicate == second
    first.refresh_from_db()
    assert first.amount == Decimal("1500.00")


def test_update_with_confirmation_is_saved(make_entry, make_payment, admin_user):
    entry = make_entry()
    first = make_payment(directory_entry=entry)
    make_payment(directory_entry=entry)

    updated = update_payment(
        actor=admin_user,
        payment=first,
        data={"amount": Decimal("2000.00")},
        confirm_duplicate=True,
    )

    assert updated.amount == Decimal("2000.00")


def test_cancelling_the_warning_does_not_persist_changes(make_entry, make_payment, admin_user):
    entry = make_entry()
    first = make_payment(directory_entry=entry)
    make_payment(directory_entry=entry)

    with pytest.raises(DuplicatePaymentWarning):
        update_payment(
            actor=admin_user,
            payment=first,
            data={"amount": Decimal("2000.00"), "notes": "No debe persistir"},
        )

    first.refresh_from_db()
    assert first.amount == Decimal("1500.00")
    assert first.notes == ""
    assert not AuditEvent.objects.filter(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    ).exists()


def test_form_save_propagates_the_duplicate_warning(make_entry, make_payment, admin_user):
    entry = make_entry()
    make_payment(directory_entry=entry)
    today = timezone.localdate()
    form = PaymentForm(
        data={
            "directory_entry": entry.pk,
            "amount": "1200.00",
            "period_year": str(today.year),
            "period_month": str(today.month),
            "deposit_date": today.isoformat(),
            "notes": "",
        }
    )

    with pytest.raises(DuplicatePaymentWarning):
        save_payment_from_form(actor=admin_user, form=form)

    assert Payment.objects.filter(directory_entry=entry).count() == 1


def test_form_confirmation_persists_the_duplicate(make_entry, make_payment, admin_user):
    entry = make_entry()
    make_payment(directory_entry=entry)
    today = timezone.localdate()
    form = PaymentForm(
        data={
            "directory_entry": entry.pk,
            "amount": "1200.00",
            "period_year": str(today.year),
            "period_month": str(today.month),
            "deposit_date": today.isoformat(),
            "notes": "",
            "confirm_duplicate": "on",
        }
    )

    payment = save_payment_from_form(actor=admin_user, form=form)

    assert payment.pk is not None
    assert Payment.objects.filter(directory_entry=entry).count() == 2
