import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import UserRole
from app.repositories.password_reset_token import PasswordResetTokenRepository
from app.repositories.user import UserRepository
from app.schemas.user import UserCreate
from app.services.password_reset import InvalidResetTokenError, PasswordResetService
from app.services.user import InvalidCredentialsError, UserService


async def _make_user(db_session: AsyncSession, password: str = "Sup3rSecret!"):
    return await UserService(UserRepository(db_session)).create_user(
        UserCreate(
            email=f"reset-{uuid.uuid4()}@example.com",
            password=password,
            full_name="Reset User",
            role=UserRole.OWNER,
        )
    )


def _service(db_session: AsyncSession) -> PasswordResetService:
    return PasswordResetService(UserRepository(db_session), PasswordResetTokenRepository(db_session))


async def test_unknown_email_issues_nothing(db_session: AsyncSession) -> None:
    assert await _service(db_session).request_reset("nobody@example.com") is None


async def test_reset_changes_password_and_token_is_single_use(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    service = _service(db_session)

    raw_token, email, _ = await service.request_reset(user.email)
    assert email == user.email

    await service.reset_password(raw_token, "N3wSecret!pass")

    users = UserService(UserRepository(db_session))
    assert (await users.authenticate(user.email, "N3wSecret!pass")).id == user.id
    with pytest.raises(InvalidCredentialsError):
        await users.authenticate(user.email, "Sup3rSecret!")
    with pytest.raises(InvalidResetTokenError):
        await service.reset_password(raw_token, "An0ther!pass")


async def test_second_request_inside_cooldown_is_ignored(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    service = _service(db_session)

    assert await service.request_reset(user.email) is not None
    assert await service.request_reset(user.email) is None


async def test_expired_token_is_rejected(db_session: AsyncSession) -> None:
    user = await _make_user(db_session)
    service = _service(db_session)
    raw_token, _, _ = await service.request_reset(user.email)

    repo = PasswordResetTokenRepository(db_session)
    from app.core.security import hash_invitation_token

    token = await repo.get_by_token_hash(hash_invitation_token(raw_token))
    token.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    await db_session.commit()

    with pytest.raises(InvalidResetTokenError):
        await service.reset_password(raw_token, "N3wSecret!pass")


async def test_forgot_password_answers_the_same_for_unknown_email(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert response.status_code == 202


async def test_reset_password_endpoint_rejects_unknown_token_and_weak_password(
    client: AsyncClient,
) -> None:
    unknown = await client.post(
        "/api/v1/auth/reset-password", json={"token": "nope", "new_password": "N3wSecret!pass"}
    )
    assert unknown.status_code == 404

    weak = await client.post(
        "/api/v1/auth/reset-password", json={"token": "nope", "new_password": "weak"}
    )
    assert weak.status_code == 422
