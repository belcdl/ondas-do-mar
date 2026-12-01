from datetime import datetime, timedelta, timezone

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import (
    generate_invitation_token,
    hash_invitation_token,
    hash_password,
)
from app.models.password_reset_token import PasswordResetToken
from app.repositories.password_reset_token import PasswordResetTokenRepository
from app.repositories.user import UserRepository

# A second request inside this window is silently ignored: stops the form
# being used to flood someone's inbox.
_COOLDOWN = timedelta(minutes=1)


class InvalidResetTokenError(NotFoundError):
    """Unknown, already-used or expired token. One error for all three on
    purpose: the caller learns nothing about which tokens ever existed."""


class PasswordResetService:
    def __init__(
        self, user_repository: UserRepository, token_repository: PasswordResetTokenRepository
    ) -> None:
        self.user_repository = user_repository
        self.token_repository = token_repository

    async def request_reset(self, email: str) -> tuple[str, str, str] | None:
        """Returns (raw_token, user_email, full_name) when an email must be
        sent, or None. The API answers identically either way, so the
        endpoint can't be used to find out which emails have an account."""
        user = await self.user_repository.get_by_email(email)
        if user is None or not user.is_active:
            return None

        now = datetime.now(timezone.utc)
        latest = await self.token_repository.latest_created_at(user.id)
        if latest is not None and now - latest < _COOLDOWN:
            return None

        await self.token_repository.mark_all_used_for_user(user.id, now)
        raw_token = generate_invitation_token()
        await self.token_repository.create(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_invitation_token(raw_token),
                expires_at=now + timedelta(minutes=get_settings().password_reset_expire_minutes),
            )
        )
        return raw_token, user.email, user.full_name

    async def reset_password(self, raw_token: str, new_password: str) -> None:
        token = await self.token_repository.get_by_token_hash(hash_invitation_token(raw_token))
        now = datetime.now(timezone.utc)
        if token is None or token.used_at is not None or token.expires_at < now:
            raise InvalidResetTokenError("This reset link is invalid or has expired")

        user = await self.user_repository.get_by_id(token.user_id)
        if user is None or not user.is_active:
            raise InvalidResetTokenError("This reset link is invalid or has expired")

        user.hashed_password = hash_password(new_password)
        await self.user_repository.update(user)
        await self.token_repository.mark_all_used_for_user(user.id, now)
