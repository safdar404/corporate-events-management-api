# Corporate Event Management API

Backend API for **Acme Corp's internal Event Management System**, built with **FastAPI**, **PostgreSQL** and **SQLAlchemy 2.0 (async)**.
Employees can create and manage events (product launches, workshops, team-building, conferences), register for them and cancel their registrations.

**Author:** Muhammad Safdar · **Course assignment:** Assignment 3, Corporate Event Management (FastAPI) · **Instructor:** Osama Izhar

🔗 **Live app:** https://corporate-events-management-api.streamlit.app/ · **Repository:** https://github.com/safdar404/corporate-events-management-api · **Demo video:** _see [SUBMISSION.md](SUBMISSION.md)_

---

## Features

| Area | What is implemented |
|---|---|
| Event CRUD | `POST/GET /events`, `GET/PUT/DELETE /events/{id}` |
| Registrations | `POST/GET /events/{id}/registrations`, `DELETE /registrations/{id}` |
| Business rules | No duplicate registration (409), capacity limit (409), event must exist (404), capacity can't be reduced below current registrations (409) |
| Validation | Pydantic v2: non-empty title/location, valid future date, capacity > 0, valid email, required fields |
| Error handling | 200, 201, 204, 401, 404, 409, 422 with a consistent `{"detail": "..."}` body |
| Docs | Swagger UI at `/docs` with tags, summaries, examples and error models |
| **Bonus** Pagination | `skip` / `limit` on both list endpoints (limit 1–100) |
| **Bonus** Search & filter | `?title=` (partial, case-insensitive) and `?date=YYYY-MM-DD`, combinable with pagination |
| **Bonus** JWT auth | Register / login, bcrypt-hashed passwords, create/update/delete events require a token, reads stay public |
| **Bonus** Async DB | SQLAlchemy 2.0 `create_async_engine` + `AsyncSession` + `asyncpg`, async/await everywhere |
| **Bonus** Unit tests | 49 pytest tests covering success and failure paths, all passing |
| Frontend (optional) | Streamlit web app (`streamlit_app.py`) that calls the API, deployable live on Streamlit Community Cloud |

---

## Project structure

```
event-api/
├── db.py            # Settings, async engine, session factory, Base, get_db dependency
├── models.py        # SQLAlchemy models: User, Event, Registration
├── schemas.py       # Pydantic request/response schemas and validators
├── services.py      # Business logic, DB queries, JWT and password hashing, domain exceptions
├── main.py          # FastAPI app, routes, auth dependency, exception handlers
├── streamlit_app.py # Optional frontend: Streamlit UI that calls the FastAPI app
├── tests/           # pytest suite (runs on in-memory SQLite, no server needed)
├── docs/screenshots # Swagger UI screenshots
├── requirements.txt
├── .env.example     # Copy to .env and fill in
└── AI_USAGE.md      # AI tools disclosure (required by the course policy)
```

**How the layers work together:** a request hits a route in `main.py` → FastAPI validates the body with a schema from `schemas.py` → the route calls a function in `services.py`, which applies the business rules and talks to the database using the models in `models.py` and a session from `db.py`. If a rule is broken, the service raises `NotFoundError`, `ConflictError` or `AuthenticationError`, and the exception handlers in `main.py` turn them into 404, 409 or 401 responses. Routes contain no business logic.

### Database schema

```
users                  events                         registrations
-----                  ------                         -------------
id (PK)                id (PK)                        id (PK)
email (unique)         title                          event_id (FK → events.id, ON DELETE CASCADE)
full_name              description                    employee_name
hashed_password        event_date (timestamptz)       employee_email
created_at             location                       registered_at
                       max_capacity                   UNIQUE (event_id, employee_email)
                       created_at, updated_at
```

---

## Installation

**Requirements:** Python 3.11+ and PostgreSQL 14+.

```bash
# 1. Clone the repository
git clone https://github.com/safdar404/corporate-events-management-api.git
cd corporate-events-management-api

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt
```

## Database configuration

1. Create the database (in **psql** or **pgAdmin**):

   ```sql
   CREATE DATABASE event_management;
   ```

2. Copy `.env.example` to `.env` and edit it:

   ```env
   DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/event_management
   SECRET_KEY=paste-a-long-random-string-here
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   ```

   Generate a secret key with `python -c "import secrets; print(secrets.token_hex(32))"`.

The tables (`users`, `events`, `registrations`) are created automatically when the app starts.

## Running the API

```bash
uvicorn main:app --reload
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>

### Trying the protected endpoints in Swagger

1. `POST /auth/register` with your email, name and password.
2. Click **Authorize** (top right), enter your **email in the `username` field** and your password, then click Authorize.
3. You can now call `POST /events`, `PUT /events/{id}` and `DELETE /events/{id}`.

---

## Frontend (Streamlit) and live demo

`streamlit_app.py` is a simple web frontend that demonstrates the API: browse/search/paginate events, register employees and cancel registrations, and log in to create, update or delete events. Every action shows the HTTP status code the API returned (201, 204, 401, 409, 422...).

**How it works:** the FastAPI app runs inside the Streamlit process and is called through FastAPI's `TestClient`, so each click goes through the real routes, Pydantic validation, business rules and JWT checks. There's no duplicated logic in the frontend.

```bash
streamlit run streamlit_app.py      # opens http://localhost:8501
```

Database used by the frontend:
- With `DATABASE_URL` in `.streamlit/secrets.toml` (see `.streamlit/secrets.toml.example`), it uses that PostgreSQL database.
- Without it, it uses a local SQLite file `demo.db`, so it starts with zero setup.

### Deploy to Streamlit Community Cloud

1. Push this repo to GitHub (public).
2. Create a free hosted PostgreSQL database, e.g. [Neon](https://neon.tech). Use the **direct** (not pooled) connection string, change `postgresql://` to `postgresql+asyncpg://`, and replace `?sslmode=require&channel_binding=require` with `?ssl=require`.
3. At [share.streamlit.io](https://share.streamlit.io) → **Create app** → choose the repo, branch `main`, main file `streamlit_app.py`, Python 3.12.
4. **Advanced settings → Secrets:** paste `DATABASE_URL` and `SECRET_KEY` (format in `.streamlit/secrets.toml.example`) → **Deploy**.

> Streamlit Cloud hosts the Streamlit app, not a public REST endpoint. To expose `/docs` publicly as well, deploy `uvicorn main:app --host 0.0.0.0 --port $PORT` on a service such as Render or Railway with the same `DATABASE_URL`.

---

## API reference

| Method | Endpoint | Auth | Success | Errors |
|---|---|---|---|---|
| POST | `/auth/register` | – | 201 | 409, 422 |
| POST | `/auth/login` | – | 200 | 401, 422 |
| GET | `/auth/me` | ✔ | 200 | 401 |
| POST | `/events` | ✔ | 201 | 401, 422 |
| GET | `/events?skip&limit&title&date` | – | 200 | 422 |
| GET | `/events/{id}` | – | 200 | 404 |
| PUT | `/events/{id}` | ✔ | 200 | 401, 404, 409, 422 |
| DELETE | `/events/{id}` | ✔ | 204 | 401, 404 |
| POST | `/events/{id}/registrations` | – | 201 | 404, 409, 422 |
| GET | `/events/{id}/registrations?skip&limit` | – | 200 | 404 |
| DELETE | `/registrations/{id}` | – | 204 | 404 |

### Example requests

```bash
# Create an event (token from /auth/login)
curl -X POST http://127.0.0.1:8000/events \
  -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"title":"Python Async Workshop","description":"Hands-on asyncio","event_date":"2027-01-20T10:00:00+05:00","location":"Conference Room B","max_capacity":30}'

# Search and paginate
curl "http://127.0.0.1:8000/events?title=python&date=2027-01-20&skip=0&limit=10"

# Register for event 1
curl -X POST http://127.0.0.1:8000/events/1/registrations \
  -H "Content-Type: application/json" \
  -d '{"employee_name":"Ayesha Khan","employee_email":"ayesha.khan@acme.com"}'
```

---

## Design decisions

- **Async end to end:** the `asyncpg` driver, `AsyncSession` and `await` on every query, so the server keeps handling other requests while waiting for PostgreSQL.
- **Business rules live in `services.py`**, not in the routes, and are reported through custom exceptions mapped to HTTP codes in one place.
- **Capacity race condition:** registration locks the event row with `SELECT ... FOR UPDATE`, so two people can't both take the last seat at the same moment.
- **Duplicates handled twice:** a service-level check gives a friendly 409, and a `UNIQUE (event_id, employee_email)` constraint is a database-level safety net. Emails are stored in lower case, so `Ali@acme.com` and `ali@acme.com` count as one person.
- **Dates:** stored as `timestamptz`. A date sent without a timezone is treated as UTC. New events must be in the future. `?date=` matches a whole UTC calendar day.
- **`PUT` updates only the fields sent** (`exclude_unset`), and capacity can't be cut below the number of current registrations.
- **Security:** bcrypt password hashing, one generic message for a wrong email or a wrong password, expiring JWTs, secrets read from `.env` (never committed).
- **Who needs a token:** per the brief, only event create/update/delete require one. Viewing events and registering stay open to employees.

---

## Running the tests

The tests use an in-memory SQLite database (via `aiosqlite`), so no PostgreSQL server is needed:

```bash
pytest
```

Expected result: **49 passed**. The suite covers:

- auth: register, duplicate email, login success/failure, token checks, 401 on protected routes
- event CRUD success paths and 404s
- validation: empty/blank title, capacity ≤ 0, invalid or past date, every missing required field
- pagination bounds, title/date filters and combined filters
- registrations: duplicate (including different letter case), capacity limit, missing event, invalid data, cancellation freeing a seat, capacity reduction conflict, cascade delete

---

## Git workflow

`main` is the stable branch. Each feature was built on its own branch and merged with `--no-ff`:
`feature/event-crud` → `feature/registrations` → `feature/pagination-search` → `feature/jwt-auth` → `feature/unit-tests` → `docs/readme-and-ai-usage` → `feature/streamlit-frontend`.
View the history with `git log --oneline --graph --all`.

## AI usage

AI assistance was used. See [AI_USAGE.md](AI_USAGE.md).
