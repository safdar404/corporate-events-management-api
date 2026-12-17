"""
Pydantic schemas used to validate incoming requests and shape outgoing responses.

Each resource has separate schemas:
  * ``...Create``   - body accepted when creating a resource,
  * ``...Update``   - body accepted when updating a resource,
  * ``...Response`` - what the API sends back to the client.
"""

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator



def _as_aware(value: datetime) -> datetime:
    """Treat a date sent without a timezone as UTC (PostgreSQL stores timestamptz)."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- #
# Events
# --------------------------------------------------------------------------- #


class EventBase(BaseModel):
    """Fields shared by event create and response schemas."""

    title: str = Field(..., min_length=1, max_length=200, examples=["Python Async Workshop"])
    description: str | None = Field(
        None, max_length=2000, examples=["Hands-on session on asyncio and FastAPI."]
    )
    event_date: datetime = Field(..., examples=["2027-01-20T10:00:00+05:00"])
    location: str = Field(..., min_length=1, max_length=200, examples=["Conference Room B, Lahore"])
    max_capacity: int = Field(..., gt=0, le=10000, examples=[30])

    @field_validator("title", "location")
    @classmethod
    def not_blank(cls, value: str) -> str:
        """Reject strings that contain only spaces and trim surrounding whitespace."""
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value


class EventCreate(EventBase):
    """Request body for ``POST /events``."""

    @field_validator("event_date")
    @classmethod
    def date_in_future(cls, value: datetime) -> datetime:
        """A new event must be scheduled in the future."""
        value = _as_aware(value)
        if value <= datetime.now(timezone.utc):
            raise ValueError("event date must be in the future")
        return value


class EventUpdate(BaseModel):
    """
    Request body for ``PUT /events/{id}``.

    All fields are optional so clients can send only what changed;
    fields that are sent are validated with the same rules as on create.
    """

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    event_date: datetime | None = None
    location: str | None = Field(None, min_length=1, max_length=200)
    max_capacity: int | None = Field(None, gt=0, le=10000)

    @field_validator("event_date")
    @classmethod
    def normalise_date(cls, value: datetime | None) -> datetime | None:
        """Store dates as timezone-aware values."""
        return _as_aware(value) if value else value

    @field_validator("title", "location")
    @classmethod
    def not_blank(cls, value: str | None) -> str | None:
        """Reject whitespace-only strings when the field is provided."""
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value


class EventResponse(EventBase):
    """Event data returned by the API."""

    id: int
    created_at: datetime
    updated_at: datetime

    # Allows building this schema directly from an SQLAlchemy object.
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- #
# Registrations
# --------------------------------------------------------------------------- #


class RegistrationCreate(BaseModel):
    """Request body for ``POST /events/{id}/registrations``."""

    employee_name: str = Field(..., min_length=1, max_length=120, examples=["Ayesha Khan"])
    employee_email: EmailStr = Field(..., examples=["ayesha.khan@acme.com"])

    @field_validator("employee_name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        """Reject whitespace-only names."""
        value = value.strip()
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("employee_email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        """Normalise emails so duplicates are detected regardless of letter case."""
        return value.lower()


class RegistrationResponse(BaseModel):
    """Registration data returned by the API."""

    id: int
    event_id: int
    employee_name: str
    employee_email: EmailStr
    registered_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- #
# Users & authentication
# --------------------------------------------------------------------------- #


class UserCreate(BaseModel):
    """Request body for ``POST /auth/register``."""

    email: EmailStr = Field(..., examples=["muhammad.safdar@acme.com"])
    full_name: str = Field(..., min_length=1, max_length=120, examples=["Muhammad Safdar"])
    password: str = Field(..., min_length=8, max_length=72, examples=["StrongPass123"])

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        """Emails are case-insensitive, so store them in lower case."""
        return value.lower()

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        """bcrypt only uses the first 72 bytes, so reject longer passwords."""
        if len(value.encode("utf-8")) > 72:
            raise ValueError("password must be at most 72 bytes")
        return value


class UserResponse(BaseModel):
    """Public user data (the password hash is never returned)."""

    id: int
    email: EmailStr
    full_name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    """Response of ``POST /auth/login``."""

    access_token: str
    token_type: str = "bearer"


class ErrorResponse(BaseModel):
    """Shape of every error body returned by the API (used in the docs)."""

    detail: str = Field(..., examples=["Event with id 42 was not found"])
