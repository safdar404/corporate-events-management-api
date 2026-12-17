"""
API endpoints and application entry point.

Run locally with:
    uvicorn main:app --reload

Interactive documentation is then available at http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

import schemas
import services
from db import get_db, init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create the database tables when the application starts."""
    await init_db()
    yield


app = FastAPI(
    title="Acme Corp - Corporate Event Management API",
    description="Create and manage internal events (product launches, workshops, "
    "team-building, conferences) and register employees for them.",
    version="1.0.0",
    lifespan=lifespan,
)

# --------------------------------------------------------------------------- #
# Exception handlers: translate service-layer errors into HTTP responses
# --------------------------------------------------------------------------- #


@app.exception_handler(services.NotFoundError)
async def not_found_handler(_: Request, exc: services.NotFoundError) -> JSONResponse:
    """Return 404 when a resource does not exist."""
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": exc.message})


@app.exception_handler(services.ConflictError)
async def conflict_handler(_: Request, exc: services.ConflictError) -> JSONResponse:
    """Return 409 when a business rule is violated."""
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": exc.message})


# Reusable documentation snippets for error responses.
NOT_FOUND = {404: {"model": schemas.ErrorResponse, "description": "Event not found"}}
# Pagination query parameters shared by all list endpoints.
SKIP = Query(0, ge=0, description="Number of records to skip")
LIMIT = Query(10, ge=1, le=100, description="Maximum number of records to return (1-100)")

CONFLICT = {409: {"model": schemas.ErrorResponse, "description": "Business rule violated"}}

# --------------------------------------------------------------------------- #
# Event endpoints
# --------------------------------------------------------------------------- #


@app.post(
    "/events",
    response_model=schemas.EventResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Events"],
    summary="Create a new event",
)
async def create_event(payload: schemas.EventCreate, db: AsyncSession = Depends(get_db)):
    """Create an event. The date must be in the future and capacity greater than zero."""
    return await services.create_event(db, payload)


@app.get(
    "/events",
    response_model=list[schemas.EventResponse],
    tags=["Events"],
    summary="List, search and filter events",
)
async def list_events(
    skip: int = SKIP,
    limit: int = LIMIT,
    title: str | None = Query(None, max_length=200, description="Case-insensitive search in the title"),
    # alias="date" keeps the URL as ?date=... without shadowing the ``date`` type in Python.
    on_date: date | None = Query(None, alias="date", description="Only events on this day, e.g. 2026-11-20"),
    db: AsyncSession = Depends(get_db),
):
    """
    Return events, soonest first. Supports pagination and filters that can be combined:

    * `GET /events?skip=0&limit=10`
    * `GET /events?title=Python`
    * `GET /events?date=2026-11-20`
    """
    return await services.list_events(db, skip=skip, limit=limit, title=title, on_date=on_date)


@app.get(
    "/events/{event_id}",
    response_model=schemas.EventResponse,
    responses=NOT_FOUND,
    tags=["Events"],
    summary="Get one event",
)
async def get_event(event_id: int, db: AsyncSession = Depends(get_db)):
    """Return a single event by its id."""
    return await services.get_event_or_404(db, event_id)


@app.put(
    "/events/{event_id}",
    response_model=schemas.EventResponse,
    responses={**NOT_FOUND, **CONFLICT},
    tags=["Events"],
    summary="Update an event",
)
async def update_event(event_id: int, payload: schemas.EventUpdate, db: AsyncSession = Depends(get_db)):
    """
    Update an existing event. Only the fields you send are changed.

    Returns **409** if the new capacity is below the number of current registrations.
    """
    return await services.update_event(db, event_id, payload)


@app.delete(
    "/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=NOT_FOUND,
    tags=["Events"],
    summary="Delete an event",
)
async def delete_event(event_id: int, db: AsyncSession = Depends(get_db)):
    """Delete an event."""
    await services.delete_event(db, event_id)


# --------------------------------------------------------------------------- #
# Registration endpoints
# --------------------------------------------------------------------------- #


@app.post(
    "/events/{event_id}/registrations",
    response_model=schemas.RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    responses={**NOT_FOUND, **CONFLICT},
    tags=["Registrations"],
    summary="Register for an event",
)
async def register_for_event(
    event_id: int, payload: schemas.RegistrationCreate, db: AsyncSession = Depends(get_db)
):
    """
    Register an employee for an event.

    * **404** - the event does not exist
    * **409** - this email is already registered, or the event is full
    """
    return await services.register_for_event(db, event_id, payload)


@app.get(
    "/events/{event_id}/registrations",
    response_model=list[schemas.RegistrationResponse],
    responses=NOT_FOUND,
    tags=["Registrations"],
    summary="List registrations for an event",
)
async def list_registrations(
    event_id: int, skip: int = SKIP, limit: int = LIMIT, db: AsyncSession = Depends(get_db)
):
    """Return a page of people registered for the event, in registration order."""
    return await services.list_registrations(db, event_id, skip=skip, limit=limit)


@app.delete(
    "/registrations/{registration_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": schemas.ErrorResponse, "description": "Registration not found"}},
    tags=["Registrations"],
    summary="Cancel a registration",
)
async def cancel_registration(registration_id: int, db: AsyncSession = Depends(get_db)):
    """Cancel a registration, which frees up a seat for someone else."""
    await services.cancel_registration(db, registration_id)
