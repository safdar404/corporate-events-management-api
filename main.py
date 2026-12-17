"""
API endpoints and application entry point.

Run locally with:
    uvicorn main:app --reload

Interactive documentation is then available at http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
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
    summary="List all events",
)
async def list_events(db: AsyncSession = Depends(get_db)):
    """Return every event, soonest first."""
    return await services.list_events(db)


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
async def list_registrations(event_id: int, db: AsyncSession = Depends(get_db)):
    """Return everyone registered for the event, in registration order."""
    return await services.list_registrations(db, event_id)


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
