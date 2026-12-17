"""
Business logic and database operations.

Routes in ``main.py`` stay thin: they call these functions and translate the
custom exceptions below into HTTP responses. Keeping the rules here means they
can be tested and reused without going through HTTP.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import models
import schemas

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


# --------------------------------------------------------------------------- #
# Events
# --------------------------------------------------------------------------- #


async def get_event_or_404(db: AsyncSession, event_id: int) -> models.Event:
    """Return the event with ``event_id`` or raise ``NotFoundError``."""
    event = await db.get(models.Event, event_id)
    if event is None:
        raise NotFoundError(f"Event with id {event_id} was not found")
    return event


async def list_events(db: AsyncSession) -> list[models.Event]:
    """Return all events ordered by date (soonest first)."""
    result = await db.execute(select(models.Event).order_by(models.Event.event_date, models.Event.id))
    return list(result.scalars().all())


async def create_event(db: AsyncSession, data: schemas.EventCreate) -> models.Event:
    """Insert a new event and return it with its generated id."""
    event = models.Event(**data.model_dump())
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return event


async def update_event(db: AsyncSession, event_id: int, data: schemas.EventUpdate) -> models.Event:
    """Update the fields that were sent in the request body."""
    event = await get_event_or_404(db, event_id)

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
