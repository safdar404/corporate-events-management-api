"""
SQLAlchemy ORM models (database tables).

Tables:
  * ``events``        - corporate events (title, date, location, capacity, ...).
  * ``registrations`` - an employee's registration for one event.
  * ``users``         - accounts that can log in (JWT) to manage events.
"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class User(Base):
    """An employee account allowed to create, update and delete events."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Only the bcrypt hash is stored - never the plain password.
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"


class Event(Base):
    """A corporate event such as a product launch, workshop or conference."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, nullable=False)

    # Audit timestamps filled in by the database server.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # One event has many registrations. Deleting an event deletes its registrations.
    registrations: Mapped[list["Registration"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"<Event id={self.id} title={self.title!r}>"


class Registration(Base):
    """An employee registered to attend an event."""

    __tablename__ = "registrations"
    # Database-level guarantee that one email can register only once per event.
    __table_args__ = (UniqueConstraint("event_id", "employee_email", name="uq_event_employee"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Stored in lower case so "Ali@Acme.com" and "ali@acme.com" count as the same person.
    employee_email: Mapped[str] = mapped_column(String(255), nullable=False)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    event: Mapped[Event] = relationship(back_populates="registrations")

    def __repr__(self) -> str:
        return f"<Registration id={self.id} event_id={self.event_id} email={self.employee_email!r}>"
