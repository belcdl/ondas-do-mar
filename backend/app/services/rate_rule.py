import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.exc import DataError, IntegrityError

from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError, ValidationError
from app.models.rate_rule import RateRule
from app.repositories.booking import BookingRepository
from app.repositories.rate_rule import RateRuleRepository
from app.schemas.rate_rule import RateRuleCreate, RateRuleUpdate

_OVERLAP_CONSTRAINT_NAME = "ex_rate_rules_no_overlap"
_MAX_RANGE_DAYS = 800  # a bit over two years of nights


class RateRuleNotFoundError(NotFoundError):
    """Raised when no rate rule exists for the given id."""


class InvalidRateRuleDatesError(ValidationError):
    """Raised when end_date is before start_date."""


class OverlappingRateRuleError(ConflictError):
    """Raised when a rate rule's date range overlaps another rule for the same apartment."""


class RateRuleInUseError(ConflictError):
    """Raised when deleting a rate rule would leave a confirmed booking's stay unpriced."""


class NoApplicableRateError(ValidationError):
    """Raised when at least one night of the requested stay has no covering rate rule."""


class MinimumStayNotMetError(BusinessRuleError):
    """Raised when the stay is shorter than the covering rate rule's min_stay."""


@dataclass(frozen=True)
class NightlyPrice:
    night: date
    price: Decimal


def _conflict_error_for(exc: IntegrityError, *, default_message: str) -> ConflictError:
    """Translate an IntegrityError into a ConflictError with an accurate message.

    Same approach as services/booking.py's _conflict_error_for: inspect the
    DB driver's diagnostics for the violated constraint name rather than
    importing a psycopg-specific exception type.
    """
    constraint_name = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
    if constraint_name == _OVERLAP_CONSTRAINT_NAME:
        return OverlappingRateRuleError(
            "This date range overlaps an existing rate rule for this apartment"
        )
    return ConflictError(default_message)


class RateRuleService:
    """Business rules for RateRule. Delegates all persistence to RateRuleRepository."""

    def __init__(
        self, repository: RateRuleRepository, booking_repository: BookingRepository
    ) -> None:
        self.repository = repository
        self.booking_repository = booking_repository

    @staticmethod
    def _validate_dates(start_date: date, end_date: date) -> None:
        if end_date < start_date:
            raise InvalidRateRuleDatesError("end_date must be on or after start_date")

    async def price_stay(
        self, apartment_id: uuid.UUID, check_in_date: date, check_out_date: date
    ) -> list[NightlyPrice]:
        """Price every stayed night from its own covering rate rule (a stay
        spanning two rules with different prices charges each night at its
        own rule's price) and enforce the min_stay of the rule covering the
        first night. check_out_date itself is never priced — it's a
        checkout day, not a stayed night. Shared by BookingService (to
        compute total_price) and AvailabilityService (to build the search
        response's price breakdown) so the rate-rule rules are defined once."""
        last_night = check_out_date - timedelta(days=1)
        rate_rules = await self.repository.list_covering_range(
            apartment_id, check_in_date, last_night
        )

        nightly_prices: list[NightlyPrice] = []
        night = check_in_date
        while night <= last_night:
            rule = next((r for r in rate_rules if r.start_date <= night <= r.end_date), None)
            if rule is None:
                raise NoApplicableRateError(
                    f"No rate rule covers {night.isoformat()} for this apartment"
                )
            nightly_prices.append(NightlyPrice(night=night, price=rule.price_per_night))
            night += timedelta(days=1)

        check_in_rule = next(
            r for r in rate_rules if r.start_date <= check_in_date <= r.end_date
        )
        stay_nights = (check_out_date - check_in_date).days
        if stay_nights < check_in_rule.min_stay:
            raise MinimumStayNotMetError(
                f"This apartment requires a minimum stay of {check_in_rule.min_stay} night(s), "
                f"but the requested stay is {stay_nights} night(s)"
            )

        return nightly_prices

    async def create_rate_rule(self, data: RateRuleCreate) -> RateRule:
        self._validate_dates(data.start_date, data.end_date)

        rate_rule = RateRule(
            apartment_id=data.apartment_id,
            start_date=data.start_date,
            end_date=data.end_date,
            price_per_night=data.price_per_night,
            min_stay=data.min_stay,
        )
        try:
            return await self.repository.create(rate_rule)
        except DataError as exc:
            raise ValidationError(
                "One or more fields exceed the maximum allowed length"
            ) from exc
        except IntegrityError as exc:
            raise _conflict_error_for(exc, default_message="Could not create rate rule") from exc

    async def get_rate_rule(self, rate_rule_id: uuid.UUID) -> RateRule:
        rate_rule = await self.repository.get_by_id(rate_rule_id)
        if rate_rule is None:
            raise RateRuleNotFoundError(f"Rate rule {rate_rule_id} not found")
        return rate_rule

    async def list_rate_rules_by_apartment(self, apartment_id: uuid.UUID) -> list[RateRule]:
        rate_rules = await self.repository.list_by_apartment(apartment_id)
        return list(rate_rules)

    async def list_rate_rules_covering_range(
        self, apartment_id: uuid.UUID, start_date: date, end_date: date
    ) -> list[RateRule]:
        """Rate rules pricing at least one day in [start_date, end_date]
        (both inclusive). Thin wrapper around the repository's
        list_covering_range, kept here so callers outside this service (e.g.
        AvailabilityService.get_pricing_calendar) go through the service
        layer rather than reaching into RateRuleRepository directly —
        price_stay uses the repository method straight since it's already
        inside this service."""
        rate_rules = await self.repository.list_covering_range(apartment_id, start_date, end_date)
        return list(rate_rules)

    async def update_rate_rule(self, rate_rule_id: uuid.UUID, data: RateRuleUpdate) -> RateRule:
        rate_rule = await self.get_rate_rule(rate_rule_id)

        updates = data.model_dump(exclude_unset=True)
        new_start = updates.get("start_date", rate_rule.start_date)
        new_end = updates.get("end_date", rate_rule.end_date)
        self._validate_dates(new_start, new_end)

        for field, value in updates.items():
            setattr(rate_rule, field, value)

        try:
            return await self.repository.update(rate_rule)
        except DataError as exc:
            raise ValidationError(
                "One or more fields exceed the maximum allowed length"
            ) from exc
        except IntegrityError as exc:
            raise _conflict_error_for(exc, default_message="Could not update rate rule") from exc

    async def delete_rate_rule(self, rate_rule_id: uuid.UUID) -> None:
        rate_rule = await self.get_rate_rule(rate_rule_id)
        has_confirmed_stay = await self.booking_repository.has_blocking_overlap(
            rate_rule.apartment_id, rate_rule.start_date, rate_rule.end_date
        )
        if has_confirmed_stay:
            raise RateRuleInUseError(
                "Cannot delete a rate rule that covers a confirmed booking's stay"
            )
        await self.repository.delete(rate_rule)

    # --- Per-night pricing from the owner's calendar -----------------------
    #
    # Storage stays "ranges of identical price" (price_stay and the public
    # calendar read it as-is), but owners edit night by night: they pick any
    # range — one night, a bridge, a whole season — and say what it costs.
    # These methods carve whatever was there before out of the way and merge
    # neighbours with identical terms back together, so the table never fills
    # up with one-night fragments.

    @staticmethod
    def _validate_range(start_date: date, end_date: date) -> None:
        if end_date < start_date:
            raise InvalidRateRuleDatesError("end_date must be on or after start_date")
        if (end_date - start_date).days + 1 > _MAX_RANGE_DAYS:
            raise InvalidRateRuleDatesError(f"Range cannot exceed {_MAX_RANGE_DAYS} days")

    async def set_price_for_range(
        self,
        apartment_id: uuid.UUID,
        start_date: date,
        end_date: date,
        price_per_night: Decimal,
        min_stay: int,
    ) -> list[RateRule]:
        """Every night in [start_date, end_date] (both inclusive) ends up
        priced at price_per_night with the given min_stay, overriding any
        rule that covered it before. Bookings keep the total they were
        created with, so repricing nights that are already booked is safe."""
        self._validate_range(start_date, end_date)
        await self._rewrite_range(
            apartment_id, start_date, end_date, replacement=(price_per_night, min_stay)
        )
        return await self.list_rate_rules_by_apartment(apartment_id)

    async def clear_range(
        self, apartment_id: uuid.UUID, start_date: date, end_date: date
    ) -> list[RateRule]:
        """Removes the price from every night in [start_date, end_date]
        (those nights become unbookable until priced again). Refused while an
        approved or confirmed stay sits on any of them — same protection as
        delete_rate_rule."""
        self._validate_range(start_date, end_date)
        if await self.booking_repository.has_blocking_overlap(apartment_id, start_date, end_date):
            raise RateRuleInUseError(
                "Cannot remove prices from nights that have an approved or confirmed booking"
            )
        await self._rewrite_range(apartment_id, start_date, end_date, replacement=None)
        return await self.list_rate_rules_by_apartment(apartment_id)

    async def _rewrite_range(
        self,
        apartment_id: uuid.UUID,
        start_date: date,
        end_date: date,
        *,
        replacement: tuple[Decimal, int] | None,
    ) -> None:
        one_day = timedelta(days=1)
        repo = self.repository
        try:
            for rule in list(await repo.list_covering_range(apartment_id, start_date, end_date)):
                if rule.start_date >= start_date and rule.end_date <= end_date:
                    await repo.remove(rule)  # swallowed whole
                elif rule.start_date < start_date and rule.end_date > end_date:
                    # The new range sits inside this rule: keep both sides.
                    tail = RateRule(
                        apartment_id=apartment_id,
                        start_date=end_date + one_day,
                        end_date=rule.end_date,
                        price_per_night=rule.price_per_night,
                        min_stay=rule.min_stay,
                    )
                    rule.end_date = start_date - one_day
                    await repo.flush()  # shrink first: no overlap while inserting the tail
                    await repo.add(tail)
                elif rule.start_date < start_date:
                    rule.end_date = start_date - one_day
                else:
                    rule.start_date = end_date + one_day
            await repo.flush()

            if replacement is not None:
                price, min_stay = replacement
                await repo.add(
                    RateRule(
                        apartment_id=apartment_id,
                        start_date=start_date,
                        end_date=end_date,
                        price_per_night=price,
                        min_stay=min_stay,
                    )
                )

            await self._merge_adjacent(apartment_id, start_date - one_day, end_date + one_day)
            await repo.commit()
        except IntegrityError as exc:
            await repo.rollback()
            raise _conflict_error_for(exc, default_message="Could not update prices") from exc
        except DataError as exc:
            await repo.rollback()
            raise ValidationError("One or more fields are out of range") from exc

    async def _merge_adjacent(
        self, apartment_id: uuid.UUID, from_date: date, to_date: date
    ) -> None:
        """Joins touching rules with identical price and min_stay, so painting
        the same price over a neighbour extends it instead of fragmenting."""
        repo = self.repository
        previous: RateRule | None = None
        for rule in list(await repo.list_covering_range(apartment_id, from_date, to_date)):
            if (
                previous is not None
                and previous.end_date + timedelta(days=1) == rule.start_date
                and previous.price_per_night == rule.price_per_night
                and previous.min_stay == rule.min_stay
            ):
                merged_end = rule.end_date
                await repo.remove(rule)  # first, or the extended rule would overlap it
                previous.end_date = merged_end
                await repo.flush()
            else:
                previous = rule
