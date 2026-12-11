"""Pruebas de los formularios de alta y edición de Pagos."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.payments.forms import PaymentForm, save_payment_from_form
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db


def form_data(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry.pk,
        "amount": "1200.00",
        "period_year": str(today.year),
        "period_month": str(today.month),
        "deposit_date": today.isoformat(),
        "notes": "Nota de prueba",
    }
    data.update(overrides)
    return data


def test_create_form_exposes_only_expected_fields():
    form = PaymentForm()

    assert set(form.fields) == {
        "directory_entry",
        "amount",
        "period_year",
        "period_month",
        "deposit_date",
        "notes",
        "confirm_duplicate",
    }
    for protected in (
        "recipient_folio",
        "recipient_name",
        "recipient_medium",
        "recipient_kind",
        "created_at",
        "updated_at",
        "created_by",
        "updated_by",
    ):
        assert protected not in form.fields


def test_edit_form_disables_the_directory_entry(make_payment):
    form = PaymentForm(instance=make_payment())

    assert "directory_entry" in form.fields
    assert form.fields["directory_entry"].disabled is True
    assert {
        "amount",
        "period_year",
        "period_month",
        "deposit_date",
        "notes",
        "confirm_duplicate",
    } <= set(form.fields)


def test_confirm_duplicate_is_a_hidden_optional_field():
    form = PaymentForm()

    assert form.fields["confirm_duplicate"].required is False
    assert form.fields["confirm_duplicate"].widget.input_type == "hidden"


def test_create_form_uses_current_period_and_date_as_defaults():
    today = timezone.localdate()
    form = PaymentForm()

    assert form.initial["period_year"] == today.year
    assert form.initial["period_month"] == today.month
    assert form.initial["deposit_date"] == today
    assert form.fields["deposit_date"].widget.attrs["max"] == today.isoformat()
    assert form.fields["period_year"].widget.attrs["max"] == today.year


def test_edit_form_does_not_reapply_current_defaults(make_payment):
    payment = make_payment()
    form = PaymentForm(instance=payment)

    assert form.initial["amount"] == payment.amount
    assert form.initial["period_year"] == payment.period_year


def test_create_form_accepts_minimal_valid_data(make_entry):
    form = PaymentForm(data=form_data(make_entry()))

    assert form.is_valid(), form.errors


def test_create_form_requires_required_fields():
    form = PaymentForm(
        data={
            "directory_entry": "",
            "amount": "",
            "period_year": "",
            "period_month": "",
            "deposit_date": "",
            "notes": "",
        }
    )

    assert not form.is_valid()
    for field in ("directory_entry", "amount", "period_year", "period_month", "deposit_date"):
        assert field in form.errors


@pytest.mark.parametrize("amount", ["0.00", "-0.01", "100.123"])
def test_create_form_rejects_invalid_amounts(make_entry, amount):
    form = PaymentForm(data=form_data(make_entry(), amount=amount))

    assert not form.is_valid()
    assert "amount" in form.errors


def test_create_form_rejects_future_period(make_entry):
    today = timezone.localdate()
    form = PaymentForm(
        data=form_data(make_entry(), period_year=str(today.year + 1), period_month="1")
    )

    assert not form.is_valid()
    assert "period_month" in form.errors


def test_create_form_rejects_future_deposit_date(make_entry):
    tomorrow = timezone.localdate() + timedelta(days=1)
    form = PaymentForm(data=form_data(make_entry(), deposit_date=tomorrow.isoformat()))

    assert not form.is_valid()
    assert "deposit_date" in form.errors


def test_create_form_accepts_past_period_and_date(make_entry):
    yesterday = timezone.localdate() - timedelta(days=1)
    form = PaymentForm(
        data=form_data(
            make_entry(),
            period_year=str(yesterday.year),
            period_month=str(yesterday.month),
            deposit_date=yesterday.isoformat(),
        )
    )

    assert form.is_valid(), form.errors


def test_notes_are_optional(make_entry):
    form = PaymentForm(data=form_data(make_entry(), notes=""))

    assert form.is_valid(), form.errors


def test_notes_are_limited_to_2000_characters(make_entry):
    valid = PaymentForm(data=form_data(make_entry(), notes="x" * 2000))
    invalid = PaymentForm(data=form_data(make_entry(), notes="x" * 2001))

    assert valid.is_valid(), valid.errors
    assert not invalid.is_valid()
    assert "notes" in invalid.errors


def test_save_payment_from_form_creates_snapshot(make_entry, admin_user):
    entry = make_entry(name="Destino del formulario", medium="Medio del formulario")
    form = PaymentForm(data=form_data(entry, recipient_name="Nombre falso"))

    payment = save_payment_from_form(actor=admin_user, form=form)

    assert payment.pk is not None
    assert payment.directory_entry == entry
    assert payment.recipient_name == "Destino del formulario"
    assert payment.recipient_medium == "Medio del formulario"
    assert form.instance == payment


def test_save_payment_from_form_updates_without_changing_the_recipient(
    make_payment,
    admin_user,
):
    payment = make_payment(amount=Decimal("1500.00"))
    original_entry = payment.directory_entry
    form = PaymentForm(
        data={
            "amount": "2000.00",
            "period_year": str(payment.period_year),
            "period_month": str(payment.period_month),
            "deposit_date": payment.deposit_date.isoformat(),
            "notes": "Editado desde el formulario",
        },
        instance=payment,
    )

    saved = save_payment_from_form(actor=admin_user, form=form)

    saved.refresh_from_db()
    assert saved.amount == Decimal("2000.00")
    assert saved.notes == "Editado desde el formulario"
    assert saved.directory_entry == original_entry


def test_save_payment_from_form_rejects_invalid_form_without_writing(make_entry, admin_user):
    form = PaymentForm(data=form_data(make_entry(), amount="0.00"))

    with pytest.raises(ValidationError):
        save_payment_from_form(actor=admin_user, form=form)

    assert Payment.objects.count() == 0
