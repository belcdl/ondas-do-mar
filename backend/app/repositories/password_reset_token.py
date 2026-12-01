import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.password_reset_token import PasswordResetToken


class PasswordResetTokenRepository:
    """Database access for PasswordResetToken. No business rules live here."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, token: PasswordResetToken) -> PasswordResetToken:
        self.db.add(token)
        try:
            await self.db.commit()
        except (IntegrityError, DataError):
            await self.db.rollback()
            raise
        await self.db.refresh(token)
        return token

    async def get_by_token_hash(self, token_hash: str) -> PasswordResetToken | None:
        result = await self.db.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def latest_created_at(self, user_id: uuid.UUID) -> datetime | None:
        result = await self.db.execute(
            select(PasswordResetToken.created_at)
            .where(PasswordResetToken.user_id == user_id)
            .order_by(PasswordResetToken.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def mark_all_used_for_user(self, user_id: uuid.UUID, used_at: datetime) -> None:
        """Burns every still-open token of the user — called when a new one is
        issued and when one is redeemed, so only the latest link ever works."""
        await self.db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id)
            .where(PasswordResetToken.used_at.is_(None))
            .values(used_at=used_at)
        )
        await self.db.commit()
