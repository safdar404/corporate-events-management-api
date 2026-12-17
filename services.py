"""
Business logic and database operations.

Routes in ``main.py`` stay thin: they call these functions and translate the
custom exceptions below into HTTP responses. Keeping the rules here means they
can be tested and reused without going through HTTP.
"""

from datetime import date, datetime, time, timedelta, timezone

import bcrypt
import jwt
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import models
import schemas
from db import settings

# --------------------------------------------------------------------------- #
# Domain exceptions (mapped to HTTP status codes in main.py)
# --------------------------------------------------------------------------- #


class ServiceError(Exception):
    """Base class for errors raised by the service layer."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(ServiceError):
    """The requested resource does not exist (HTTP 404)."""


class ConflictError(ServiceError):
    """The request conflicts with the current state, e.g. a duplicate (HTTP 409)."""


class AuthenticationError(ServiceError):
    """Missing, invalid or expired credentials (HTTP 401)."""


# --------------------------------------------------------------------------- #
# Authentication: password hashing and JWT tokens
# --------------------------------------------------------------------------- #


def hash_password(password: str) -> str:
    """Hash a plain password with bcrypt (a random salt is included in the hash)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Check a plain password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:  # e.g. password longer than 72 bytes
        return False


def create_access_token(user_id: int) -> str:
    """Create a signed JWT whose subject (``sub``) is the user's id."""
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "exp": expires}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


async def register_user(db: AsyncSession, data: schemas.UserCreate) -> models.User:
    """Create a user account (409 if the email is already taken)."""
    existing = await db.execute(select(models.User.id).where(models.User.email == data.email))
    if existing.first() is not None:
        raise ConflictError(f"A user with email {data.email} already exists")

    user = models.User(
        email=data.email, full_name=data.full_name.strip(), hashed_password=hash_password(data.password)
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> str:
    """Check email + password and return a new access token, or raise ``AuthenticationError``."""
    result = await db.execute(select(models.User).where(models.User.email == email.lower().strip()))
    user = result.scalar_one_or_none()
    # Same message for "unknown email" and "wrong password" so attackers can't tell which.
    if user is None or not verify_password(password, user.hashed_password):
        raise AuthenticationError("Incorrect email or password")
    return create_access_token(user.id)


async def get_user_from_token(db: AsyncSession, token: str) -> models.User:
    """Decode a JWT and return the matching user, or raise ``AuthenticationError``."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired") from exc
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise AuthenticationError("Invalid authentication token") from exc

    user = await db.get(models.User, user_id)
    if user is None:
        raise AuthenticationError("User for this token no longer exists")
    return user


# --------------------------------------------------------------------------- #
# Events
# --------------------------------------------------------------------------- #


async def get_event_or_404(db: AsyncSession, event_id: int) -> models.Event:
    """Return the event with ``event_id`` or raise ``NotFoundError``."""
    event = await db.get(models.Event, event_id)
    if event is None:
        raise NotFoundError(f"Event with id {event_id} was not found")
    return event


async def list_events(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 10,
    title: str | None = None,
    on_date: date | None = None,
) -> list[models.Event]:
    """
    Return events ordered by date (soonest first), with optional filters.

    Args:
        skip: number of records to skip (pagination offset).
        limit: maximum number of records to return (page size).
        title: case-insensitive partial match on the title, e.g. "python".
        on_date: only events taking place on this calendar day (UTC).
    """
    query = select(models.Event)

    if title:
        # ILIKE = case-insensitive LIKE; % on both sides = "contains".
        query = query.where(models.Event.title.ilike(f"%{title.strip()}%"))

    if on_date:
        # Match the whole day: from 00:00 up to (but not including) 00:00 the next day.
        day_start = datetime.combine(on_date, time.min, tzinfo=timezone.utc)
        query = query.where(
            models.Event.event_date >= day_start,
            models.Event.event_date < day_start + timedelta(days=1),
        )

    query = query.order_by(models.Event.event_date, models.Event.id).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def create_event(db: AsyncSession, data: schemas.EventCreate) -> models.Event:
    """Insert a new event and return it with its generated id."""
    event = models.Event(**data.model_dump())
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


async def count_registrations(db: AsyncSession, event_id: int) -> int:
    """Return how many registrations an event currently has."""
    result = await db.execute(
        select(func.count(models.Registration.id)).where(models.Registration.event_id == event_id)
    )
    return result.scalar_one()


async def update_event(db: AsyncSession, event_id: int, data: schemas.EventUpdate) -> models.Event:
    """
    Update the fields that were sent in the request body.

    Raises ``ConflictError`` if the new capacity is lower than the number of
    people already registered (we never silently drop attendees).
    """
    event = await get_event_or_404(db, event_id)

    if data.max_capacity is not None:
        registered = await count_registrations(db, event_id)
        if data.max_capacity < registered:
            raise ConflictError(
                f"Cannot reduce capacity to {data.max_capacity}: "
                f"{registered} employees are already registered"
            )

    # exclude_unset=True -> only the fields the client actually sent.
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(event, field, value)

    await db.commit()
    await db.refresh(event)
    return event


async def delete_event(db: AsyncSession, event_id: int) -> None:
    """Delete an event."""
    event = await get_event_or_404(db, event_id)
    await db.delete(event)
    await db.commit()


# --------------------------------------------------------------------------- #
# Registrations
# --------------------------------------------------------------------------- #


async def register_for_event(
    db: AsyncSession, event_id: int, data: schemas.RegistrationCreate
) -> models.Registration:
    """
    Register an employee for an event, enforcing the business rules:

    1. The event must exist                        -> ``NotFoundError`` (404)
    2. The same employee cannot register twice     -> ``ConflictError`` (409)
    3. The event cannot exceed its maximum capacity -> ``ConflictError`` (409)
    """
    # Rule 1. ``with_for_update`` locks the event row (on PostgreSQL) until we commit,
    # so two simultaneous requests cannot both take the last free seat.
    result = await db.execute(
        select(models.Event).where(models.Event.id == event_id).with_for_update()
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise NotFoundError(f"Event with id {event_id} was not found")

    # Rule 2. Same email already registered for this event?
    duplicate = await db.execute(
        select(models.Registration.id).where(
            models.Registration.event_id == event_id,
            models.Registration.employee_email == data.employee_email,
        )
    )
    if duplicate.first() is not None:
        raise ConflictError(f"{data.employee_email} is already registered for this event")

    # Rule 3. Is there still a free seat?
    if await count_registrations(db, event_id) >= event.max_capacity:
        raise ConflictError(f"Event is full (maximum capacity {event.max_capacity} reached)")

    registration = models.Registration(event_id=event_id, **data.model_dump())
    db.add(registration)
    try:
        await db.commit()
    except IntegrityError as exc:
        # Safety net: the unique constraint caught a duplicate that slipped past rule 2
        # (e.g. two identical requests arriving at the same moment).
        await db.rollback()
        raise ConflictError(f"{data.employee_email} is already registered for this event") from exc

    await db.refresh(registration)
    return registration


async def list_registrations(
    db: AsyncSession, event_id: int, skip: int = 0, limit: int = 10
) -> list[models.Registration]:
    """Return a page of registrations for an event (404 if the event does not exist)."""
    await get_event_or_404(db, event_id)
    result = await db.execute(
        select(models.Registration)
        .where(models.Registration.event_id == event_id)
        .order_by(models.Registration.registered_at, models.Registration.id)
        .offset(skip)
        .limit(limit)
    )
    return list(result.scalars().all())


async def cancel_registration(db: AsyncSession, registration_id: int) -> None:
    """Delete (cancel) a registration, freeing up a seat."""
    registration = await db.get(models.Registration, registration_id)
    if registration is None:
        raise NotFoundError(f"Registration with id {registration_id} was not found")
    await db.delete(registration)
    await db.commit()
