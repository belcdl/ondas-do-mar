import uuid
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import pytest
import stripe
from fastapi import BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import BookingStatus
from app.models.payment import PaymentStatus
from app.repositories.apartment import ApartmentRepository
from app.repositories.blocked_date import BlockedDateRepository
from app.repositories.booking import BookingRepository
from app.repositories.owner import OwnerRepository
from app.repositories.owner_invitation import OwnerInvitationRepository
from app.repositories.payment import PaymentRepository
from app.repositories.rate_rule import RateRuleRepository
from app.repositories.user import UserRepository
from app.schemas.apartment import ApartmentCreate
from app.schemas.booking import BookingCreate
from app.schemas.owner import OwnerCreate
from app.schemas.rate_rule import RateRuleCreate
from app.services.apartment import ApartmentService
from app.services.booking import BookingService
from app.services.email import EmailService
from app.services.owner import OwnerService
from app.services.payment import (
    BookingNotPayableError,
    InvalidWebhookSignatureError,
    PaymentService,
)
from app.services.rate_rule import RateRuleService


def _owner_service(db_session: AsyncSession) -> OwnerService:
    return OwnerService(
        OwnerRepository(db_session),
        OwnerInvitationRepository(db_session),
        UserRepository(db_session),
    )


async def _make_owner(db_session: AsyncSession, **overrides: str | None):
    service = _owner_service(db_session)
    payload = {
        "full_name": "Test Owner",
        "email": f"owner-{uuid.uuid4()}@example.com",
        "phone": None,
    }
    payload.update(overrides)
    return await service.create_owner(OwnerCreate(**payload))


async def _make_apartment(db_session: AsyncSession, owner_id: uuid.UUID, **overrides: object):
    service = ApartmentService(ApartmentRepository(db_session), OwnerRepository(db_session))
    payload = {
        "owner_id": owner_id,
        "name": "Casa Azul",
        "address_line": "Rua da Praia 12",
        "city": "Porto",
        "country": "Portugal",
    }
    payload.update(overrides)
    return await service.create_apartment(ApartmentCreate(**payload))


def _rate_rule_service(db_session: AsyncSession) -> RateRuleService:
    return RateRuleService(RateRuleRepository(db_session), BookingRepository(db_session))


async def _make_rate_rule(db_session: AsyncSession, apartment_id: uuid.UUID, **overrides: object):
    service = _rate_rule_service(db_session)
    payload = {
        "apartment_id": apartment_id,
        "start_date": date.today(),
        "end_date": date.today() + timedelta(days=400),
        "price_per_night": Decimal("90.00"),
        "min_stay": 1,
    }
    payload.update(overrides)
    return await service.create_rate_rule(RateRuleCreate(**payload))


def _booking_service(db_session: AsyncSession) -> BookingService:
    return BookingService(
        BookingRepository(db_session),
        ApartmentRepository(db_session),
        OwnerRepository(db_session),
        _rate_rule_service(db_session),
        BlockedDateRepository(db_session),
    )


async def _approved_booking(db_session: AsyncSession, apartment_id: uuid.UUID):
    """A request the owner has approved — the only state a guest can pay from."""
    service = _booking_service(db_session)
    booking = await service.create_booking(_booking_payload(apartment_id))
    return await service.approve_booking(booking.id)


def _booking_payload(apartment_id: uuid.UUID, **overrides: object) -> BookingCreate:
    payload = {
        "apartment_id": apartment_id,
        "guest_full_name": "Jane Guest",
        "guest_email": "jane@example.com",
        "guest_phone": None,
        "guest_count": 2,
        "check_in_date": date.today() + timedelta(days=10),
        "check_out_date": date.today() + timedelta(days=15),
    }
    payload.update(overrides)
    return BookingCreate(**payload)


def _payment_service(db_session: AsyncSession, email_service: EmailService | None = None) -> PaymentService:
    return PaymentService(
        PaymentRepository(db_session),
        ApartmentRepository(db_session),
        _booking_service(db_session),
        email_service if email_service is not None else EmailService(),
    )


class _FakeStripeCheckout:
    """Records every call made to stripe.checkout.Session.create and returns
    a fake session with an incrementing id, so a test can assert both what
    was sent to Stripe and that a retry produces a distinct session."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def create(self, **kwargs: object) -> SimpleNamespace:
        self.calls.append(kwargs)
        session_id = f"cs_test_{len(self.calls)}"
        return SimpleNamespace(
            id=session_id, url=f"https://checkout.stripe.com/c/pay/{session_id}"
        )


def _patch_stripe_checkout(monkeypatch: pytest.MonkeyPatch) -> _FakeStripeCheckout:
    fake = _FakeStripeCheckout()
    monkeypatch.setattr("stripe.checkout.Session.create", fake.create)
    return fake


def _patch_construct_event(monkeypatch: pytest.MonkeyPatch, result: dict | Exception) -> None:
    def _construct_event(payload: bytes, sig_header: str, secret: str | None) -> dict:
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr("stripe.Webhook.construct_event", _construct_event)


def _completed_event(checkout_session_id: str, payment_intent_id: str) -> dict:
    return {
        "type": "checkout.session.completed",
        "data": {"object": {"id": checkout_session_id, "payment_intent": payment_intent_id}},
    }


def _expired_event(checkout_session_id: str) -> dict:
    return {
        "type": "checkout.session.expired",
        "data": {"object": {"id": checkout_session_id}},
    }


async def test_create_checkout_session_creates_pending_payment(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id, price_per_night=Decimal("120.00"))
    booking = await _approved_booking(db_session, apartment.id)

    fake = _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)
    checkout_url = await service.create_checkout_session(booking.id)

    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["line_items"][0]["price_data"]["unit_amount"] == int(booking.total_price * 100)
    assert call["line_items"][0]["price_data"]["currency"] == booking.currency.lower()
    assert call["metadata"]["booking_id"] == str(booking.id)
    assert checkout_url == "https://checkout.stripe.com/c/pay/cs_test_1"

    payment = await PaymentRepository(db_session).get_by_booking_id(booking.id)
    assert payment is not None
    assert payment.status == PaymentStatus.PENDING
    assert payment.stripe_checkout_session_id == "cs_test_1"
    assert payment.amount == booking.total_price
    assert payment.currency == booking.currency


async def test_create_checkout_session_non_pending_booking_raises(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking_service = _booking_service(db_session)
    booking = await booking_service.create_booking(_booking_payload(apartment.id))
    await booking_service.confirm_booking(booking.id)

    _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)

    with pytest.raises(BookingNotPayableError):
        await service.create_checkout_session(booking.id)


async def test_create_checkout_session_retry_updates_existing_payment(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A guest abandoning Stripe's page and retrying must update the same
    Payment row (booking_id is unique) rather than hitting the DB's unique
    constraint or leaving a stale session id behind."""
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    fake = _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)

    first_url = await service.create_checkout_session(booking.id)
    second_url = await service.create_checkout_session(booking.id)

    assert len(fake.calls) == 2
    assert first_url != second_url

    payment_repository = PaymentRepository(db_session)
    payment = await payment_repository.get_by_booking_id(booking.id)
    assert payment is not None
    assert payment.stripe_checkout_session_id == "cs_test_2"
    assert payment.status == PaymentStatus.PENDING


async def test_webhook_checkout_completed_confirms_booking(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)
    await service.create_checkout_session(booking.id)

    event = _completed_event("cs_test_1", "pi_test_123")
    _patch_construct_event(monkeypatch, event)
    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    payment = await PaymentRepository(db_session).get_by_booking_id(booking.id)
    assert payment is not None
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.stripe_payment_intent_id == "pi_test_123"

    confirmed_booking = await _booking_service(db_session).get_booking(booking.id)
    assert confirmed_booking.status == BookingStatus.CONFIRMED
    assert confirmed_booking.confirmed_at is not None


async def test_webhook_completed_event_schedules_booking_confirmation_email(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The confirmation email must be scheduled via BackgroundTasks (so it
    runs after the response is sent back to Stripe), with the confirmed
    booking, its apartment and its owner as arguments."""
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    fake_email_service = mock.Mock()
    fake_email_service.send_booking_confirmation = mock.Mock()

    _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session, email_service=fake_email_service)
    await service.create_checkout_session(booking.id)

    _patch_construct_event(monkeypatch, _completed_event("cs_test_1", "pi_test_123"))
    background_tasks = BackgroundTasks()
    await service.handle_webhook_event(b"{}", "sig_header", background_tasks)

    assert len(background_tasks.tasks) == 1
    task = background_tasks.tasks[0]
    assert task.func == fake_email_service.send_booking_confirmation
    scheduled_booking, scheduled_apartment, scheduled_owner = task.args
    assert scheduled_booking.id == booking.id
    assert scheduled_apartment.id == apartment.id
    assert scheduled_owner.id == owner.id


async def test_webhook_is_idempotent_on_duplicate_event(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Stripe delivers webhooks at-least-once, so this event WILL fire more
    than once in practice — a second delivery must be a harmless no-op."""
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)
    await service.create_checkout_session(booking.id)

    event = _completed_event("cs_test_1", "pi_test_123")
    _patch_construct_event(monkeypatch, event)
    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    booking_service = _booking_service(db_session)
    first_confirmed = await booking_service.get_booking(booking.id)

    # Second delivery of the exact same event.
    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    second_confirmed = await booking_service.get_booking(booking.id)
    assert second_confirmed.status == BookingStatus.CONFIRMED
    assert second_confirmed.confirmed_at == first_confirmed.confirmed_at


async def test_webhook_invalid_signature_raises(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_construct_event(
        monkeypatch, stripe.error.SignatureVerificationError("bad signature", "sig_header")
    )
    service = _payment_service(db_session)

    with pytest.raises(InvalidWebhookSignatureError):
        await service.handle_webhook_event(b"{}", "not-a-real-signature", BackgroundTasks())


async def test_webhook_ignores_unhandled_event_types(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    event = {"type": "payment_intent.created", "data": {"object": {"id": "pi_test_999"}}}
    _patch_construct_event(monkeypatch, event)
    service = _payment_service(db_session)

    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    unchanged_booking = await _booking_service(db_session).get_booking(booking.id)
    assert unchanged_booking.status == BookingStatus.APPROVED
    assert await PaymentRepository(db_session).get_by_booking_id(booking.id) is None


async def test_webhook_checkout_expired_marks_payment_failed(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    fake = _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)
    await service.create_checkout_session(booking.id)

    _patch_construct_event(monkeypatch, _expired_event("cs_test_1"))
    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    payment = await PaymentRepository(db_session).get_by_booking_id(booking.id)
    assert payment is not None
    assert payment.status == PaymentStatus.FAILED

    unchanged_booking = await _booking_service(db_session).get_booking(booking.id)
    assert unchanged_booking.status == BookingStatus.APPROVED

    # The retry path (create_checkout_session's existing branch for any
    # non-SUCCEEDED payment) must still work after the failure.
    retry_url = await service.create_checkout_session(booking.id)

    assert len(fake.calls) == 2
    assert retry_url == "https://checkout.stripe.com/c/pay/cs_test_2"
    retried_payment = await PaymentRepository(db_session).get_by_booking_id(booking.id)
    assert retried_payment is not None
    assert retried_payment.status == PaymentStatus.PENDING
    assert retried_payment.stripe_checkout_session_id == "cs_test_2"


async def test_webhook_expired_after_completed_is_noop(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Webhook delivery order isn't guaranteed — an expired event arriving
    after a completed one for the same session must not downgrade a
    SUCCEEDED payment (or un-confirm the booking)."""
    owner = await _make_owner(db_session)
    apartment = await _make_apartment(db_session, owner.id)
    await _make_rate_rule(db_session, apartment.id)
    booking = await _approved_booking(db_session, apartment.id)

    _patch_stripe_checkout(monkeypatch)
    service = _payment_service(db_session)
    await service.create_checkout_session(booking.id)

    _patch_construct_event(monkeypatch, _completed_event("cs_test_1", "pi_test_123"))
    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    _patch_construct_event(monkeypatch, _expired_event("cs_test_1"))
    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())

    payment = await PaymentRepository(db_session).get_by_booking_id(booking.id)
    assert payment is not None
    assert payment.status == PaymentStatus.SUCCEEDED
    assert payment.stripe_payment_intent_id == "pi_test_123"

    booking_after = await _booking_service(db_session).get_booking(booking.id)
    assert booking_after.status == BookingStatus.CONFIRMED


async def test_webhook_expired_for_unknown_session_does_not_raise(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch_construct_event(monkeypatch, _expired_event("cs_test_does_not_exist"))
    service = _payment_service(db_session)

    await service.handle_webhook_event(b"{}", "sig_header", BackgroundTasks())
