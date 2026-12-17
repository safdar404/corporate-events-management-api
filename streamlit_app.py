"""
Streamlit frontend for the Corporate Event Management API.

The FastAPI backend (``main.app``) runs inside this Streamlit process and is called
through FastAPI's ``TestClient``, which sends real HTTP-style requests to the app.
So every button below goes through the same routes, validation, business rules
and status codes that Swagger UI uses. Nothing is duplicated in the frontend.

Run locally:
    streamlit run streamlit_app.py

Database:
    * If ``DATABASE_URL`` is set (in ``.streamlit/secrets.toml`` or the environment),
      that database is used, e.g. a free hosted PostgreSQL such as Neon or Supabase.
    * Otherwise a local SQLite file (``demo.db``) is used, so the demo always starts.
"""

import asyncio
import os
from datetime import date, datetime, time, timedelta, timezone

import streamlit as st

# --------------------------------------------------------------------------- #
# Configuration: must run BEFORE importing the backend (db.py reads env vars)
# --------------------------------------------------------------------------- #


def _load_secrets_into_env() -> None:
    """Copy Streamlit secrets (DATABASE_URL, SECRET_KEY, ...) into environment variables."""
    try:
        for key in ("DATABASE_URL", "SECRET_KEY", "ALGORITHM", "ACCESS_TOKEN_EXPIRE_MINUTES"):
            if key in st.secrets:
                os.environ[key] = str(st.secrets[key])
    except Exception:  # no secrets.toml file at all - that's fine for local runs
        pass
    # Fallback so the demo works with zero setup.
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./demo.db")


def _check_database() -> str | None:
    """
    Try to connect to the configured database once.

    If it cannot be reached (wrong host, password, SSL setting...), switch to the
    local SQLite demo database so the app still starts, and return the reason.
    """
    url = os.environ["DATABASE_URL"]
    if url.startswith("sqlite"):
        return None

    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def ping() -> None:
        engine = create_async_engine(url)
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        finally:
            await engine.dispose()

    try:
        asyncio.run(asyncio.wait_for(ping(), timeout=15))
        return None
    except Exception as exc:  # any connection problem -> fall back to SQLite
        os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./demo.db"
        return f"{type(exc).__name__}: {exc}"


_load_secrets_into_env()
DB_ERROR = _check_database()

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402  (the FastAPI application)

st.set_page_config(page_title="Acme Corp · Event Management", page_icon="📅", layout="wide")


@st.cache_resource
def get_api() -> TestClient:
    """
    Start the FastAPI app once per server and return a client for it.

    Entering the client runs the app's lifespan (which creates the tables) and keeps
    one event loop alive for the async database engine.
    """
    client = TestClient(main.app)
    client.__enter__()
    return client


api = get_api()

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

if "token" not in st.session_state:
    st.session_state.token = None
    st.session_state.user = None


def auth_headers() -> dict:
    """Authorization header for protected endpoints (empty if logged out)."""
    return {"Authorization": f"Bearer {st.session_state.token}"} if st.session_state.token else {}


def show_result(response, success_message: str, refresh: bool = False) -> bool:
    """
    Show the HTTP status code and the API's message. Return True on success.

    With ``refresh=True`` a successful change reloads the page so every tab shows
    the new data; the success message is kept in ``st.session_state.flash`` and
    shown at the top after the reload.
    """
    code = response.status_code
    if code < 300:
        if refresh:
            st.session_state.flash = f"**{code}** · {success_message}"
            st.rerun()
        st.success(f"**{code}** · {success_message}")
        return True
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = response.text
    if isinstance(detail, list):  # 422 validation errors: list of {loc, msg}
        detail = "; ".join(f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in detail)
    st.error(f"**{code}** · {detail}")
    return False


def format_date(value: str) -> str:
    """Turn an ISO date from the API into a friendly string."""
    return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%a %d %b %Y, %H:%M")


def to_iso(day: date, at: time) -> str:
    """Combine date and time inputs into an ISO-8601 UTC string for the API."""
    return datetime.combine(day, at, tzinfo=timezone.utc).isoformat()


def fetch_all_events() -> list[dict]:
    """Load every event page by page (the API returns at most 100 per request)."""
    events, skip = [], 0
    while True:
        page = api.get("/events", params={"skip": skip, "limit": 100}).json()
        events += page
        if len(page) < 100:
            return events
        skip += 100


# --------------------------------------------------------------------------- #
# Sidebar: authentication
# --------------------------------------------------------------------------- #

with st.sidebar:
    st.header("🔐 Account")
    if st.session_state.token:
        st.write(f"Logged in as **{st.session_state.user['full_name']}**")
        st.caption(st.session_state.user["email"])
        if st.button("Log out", use_container_width=True):
            st.session_state.token = st.session_state.user = None
            st.rerun()
    else:
        login_tab, register_tab = st.tabs(["Log in", "Register"])
        with login_tab:
            with st.form("login"):
                email = st.text_input("Email")
                password = st.text_input("Password", type="password")
                if st.form_submit_button("Log in", use_container_width=True):
                    r = api.post("/auth/login", data={"username": email, "password": password})
                    if show_result(r, "Logged in"):
                        st.session_state.token = r.json()["access_token"]
                        st.session_state.user = api.get("/auth/me", headers=auth_headers()).json()
                        st.rerun()
        with register_tab:
            with st.form("register"):
                full_name = st.text_input("Full name")
                email = st.text_input("Email ")
                password = st.text_input("Password (min 8 characters)", type="password")
                if st.form_submit_button("Create account", use_container_width=True):
                    r = api.post(
                        "/auth/register", json={"full_name": full_name, "email": email, "password": password}
                    )
                    show_result(r, "Account created, now log in")

    st.divider()
    st.caption(
        "Reading events and registering are public. Creating, editing and deleting "
        "events requires login (JWT), the same as in the API."
    )
    st.caption("Built by Muhammad Safdar · FastAPI · SQLAlchemy async · Streamlit")

# --------------------------------------------------------------------------- #
# Main area
# --------------------------------------------------------------------------- #

st.title("📅 Acme Corp · Corporate Event Management")
st.caption("Product launches, workshops, team-building and conferences, all in one place.")

if DB_ERROR:
    st.warning(
        "Could not connect to the PostgreSQL database in `DATABASE_URL`, so this demo is "
        "using a temporary SQLite database (data resets when the app restarts). "
        "Check the host, password and `?ssl=require` in your Streamlit secrets.\n\n"
        f"Reason: `{DB_ERROR[:200]}`"
    )
else:
    st.caption(
        "🗄️ Database: " + ("PostgreSQL" if os.environ["DATABASE_URL"].startswith("postgresql") else "SQLite (demo)")
    )

# Message from the last successful change (see show_result).
if flash := st.session_state.pop("flash", None):
    st.success(flash)

# key=... makes the selected tab survive reruns, so after an action you stay on the same tab.
browse_tab, register_tab, manage_tab = st.tabs(
    ["🔎 Browse events", "📝 Registrations", "🛠️ Manage events"], key="main_tab", on_change="rerun"
)

# ----- Browse: search, filter, paginate ------------------------------------ #
with browse_tab:
    c1, c2, c3 = st.columns([3, 2, 1])
    title_query = c1.text_input("Search by title", placeholder="e.g. Python")
    use_date = c2.checkbox("Filter by date")
    day_filter = c2.date_input("Date", value=date.today(), disabled=not use_date, label_visibility="collapsed")
    page_size = c3.selectbox("Per page", [5, 10, 20], index=1)

    if "page" not in st.session_state:
        st.session_state.page = 0

    params = {"skip": st.session_state.page * page_size, "limit": page_size}
    if title_query.strip():
        params["title"] = title_query.strip()
    if use_date:
        params["date"] = day_filter.isoformat()

    response = api.get("/events", params=params)
    events = response.json() if response.status_code == 200 else []
    st.caption(f"`GET /events?{'&'.join(f'{k}={v}' for k, v in params.items())}` → {response.status_code}")

    if not events:
        st.info("No events found. Log in and create one in **Manage events**.")
    for ev in events:
        taken = len(api.get(f"/events/{ev['id']}/registrations", params={"limit": 100}).json())
        with st.container(border=True):
            left, right = st.columns([4, 1])
            left.subheader(f"#{ev['id']} · {ev['title']}")
            left.write(f"🗓️ {format_date(ev['event_date'])} UTC   ·   📍 {ev['location']}")
            if ev.get("description"):
                left.caption(ev["description"])
            right.metric("Seats taken", f"{taken} / {ev['max_capacity']}")
            right.progress(min(taken / ev["max_capacity"], 1.0))

    prev_col, page_col, next_col = st.columns([1, 2, 1])
    if prev_col.button("◀ Previous", disabled=st.session_state.page == 0):
        st.session_state.page -= 1
        st.rerun()
    page_col.markdown(f"<p style='text-align:center'>Page {st.session_state.page + 1}</p>", unsafe_allow_html=True)
    if next_col.button("Next ▶", disabled=len(events) < page_size):
        st.session_state.page += 1
        st.rerun()

# ----- Registrations: register, list, cancel ------------------------------- #
with register_tab:
    all_events = fetch_all_events()
    if not all_events:
        st.info("There are no events yet.")
    else:
        labels = {f"#{e['id']} · {e['title']} ({format_date(e['event_date'])})": e for e in all_events}
        chosen = labels[st.selectbox("Event", list(labels))]

        with st.form("register_employee", clear_on_submit=True):
            st.markdown("**Register an employee**")
            n1, n2 = st.columns(2)
            employee_name = n1.text_input("Employee name")
            employee_email = n2.text_input("Employee email")
            if st.form_submit_button("Register"):
                r = api.post(
                    f"/events/{chosen['id']}/registrations",
                    json={"employee_name": employee_name, "employee_email": employee_email},
                )
                show_result(r, f"{employee_email} registered for {chosen['title']}", refresh=True)

        registrations = api.get(f"/events/{chosen['id']}/registrations", params={"limit": 100}).json()
        st.markdown(f"**Attendees ({len(registrations)} / {chosen['max_capacity']})**")
        if not registrations:
            st.caption("Nobody has registered yet.")
        for reg in registrations:
            a, b, c = st.columns([3, 3, 1])
            a.write(reg["employee_name"])
            b.write(reg["employee_email"])
            if c.button("Cancel", key=f"cancel-{reg['id']}"):
                r = api.delete(f"/registrations/{reg['id']}")
                show_result(r, "Registration cancelled", refresh=True)

# ----- Manage: create, update, delete (JWT required) ----------------------- #
with manage_tab:
    if not st.session_state.token:
        st.warning("Log in from the sidebar to create, update or delete events. The API returns **401** otherwise.")

    st.markdown("### ➕ Create event")
    with st.form("create_event", clear_on_submit=True):
        title = st.text_input("Title")
        description = st.text_area("Description")
        d1, d2, d3, d4 = st.columns(4)
        event_day = d1.date_input("Date", value=date.today() + timedelta(days=7))
        event_time = d2.time_input("Time (UTC)", value=time(10, 0))
        location = d3.text_input("Location")
        capacity = d4.number_input("Max capacity", min_value=0, value=20, step=1)
        if st.form_submit_button("Create event"):
            r = api.post(
                "/events",
                headers=auth_headers(),
                json={
                    "title": title,
                    "description": description or None,
                    "event_date": to_iso(event_day, event_time),
                    "location": location,
                    "max_capacity": int(capacity),
                },
            )
            show_result(r, f"Event '{title}' created", refresh=True)

    events_for_edit = fetch_all_events()
    if events_for_edit:
        st.markdown("### ✏️ Update or delete event")
        options = {f"#{e['id']} · {e['title']}": e for e in events_for_edit}
        ev = options[st.selectbox("Choose event", list(options))]
        current = datetime.fromisoformat(ev["event_date"].replace("Z", "+00:00"))

        with st.form(f"edit_{ev['id']}"):
            new_title = st.text_input("Title", value=ev["title"])
            new_description = st.text_area("Description", value=ev.get("description") or "")
            e1, e2, e3, e4 = st.columns(4)
            new_day = e1.date_input("Date", value=current.date())
            new_time = e2.time_input("Time (UTC)", value=current.time())
            new_location = e3.text_input("Location", value=ev["location"])
            new_capacity = e4.number_input("Max capacity", min_value=0, value=ev["max_capacity"], step=1)
            save, delete = st.columns(2)
            do_save = save.form_submit_button("💾 Save changes", use_container_width=True)
            do_delete = delete.form_submit_button("🗑️ Delete event", use_container_width=True)

        if do_save:
            r = api.put(
                f"/events/{ev['id']}",
                headers=auth_headers(),
                json={
                    "title": new_title,
                    "description": new_description or None,
                    "event_date": to_iso(new_day, new_time),
                    "location": new_location,
                    "max_capacity": int(new_capacity),
                },
            )
            show_result(r, "Event updated", refresh=True)
        if do_delete:
            r = api.delete(f"/events/{ev['id']}", headers=auth_headers())
            show_result(r, "Event deleted", refresh=True)
