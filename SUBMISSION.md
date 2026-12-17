# Assignment 3 Submission: Corporate Event Management API (FastAPI)

**Student:** Muhammad Safdar
**Instructor:** Osama Izhar
**Due:** 21 December 2026

## Links

| Item | Link |
|---|---|
| GitHub repository (public, feature branches merged into `main`) | https://github.com/safdar404/corporate-events-management-api |
| Live app (Streamlit frontend running the FastAPI backend) | https://corporate-events-management-api.streamlit.app/ |
| Demo video (mandatory) | **_ADD VIDEO LINK HERE_** |

## Submission checklist

| # | Requirement (from the brief) | Where |
|---|---|---|
| 1 | Link to public GitHub repository | Table above |
| 2 | Complete source code with the required structure | `db.py`, `models.py`, `schemas.py`, `services.py`, `main.py` |
| 3 | `requirements.txt` | `requirements.txt` |
| 4 | `README.md` with installation, database configuration and run instructions | `README.md` |
| 5 | Swagger UI screenshots | `docs/screenshots/` |
| 6 | AI usage documentation | `AI_USAGE.md` |
| 7 | Demo video | Table above |

## Features delivered

- **Mandatory:** event CRUD; registrations (register, list, cancel); business rules (no duplicates → 409, capacity limit → 409, missing event → 404); Pydantic validation; correct HTTP status codes; Swagger docs at `/docs`.
- **Bonus:** pagination (`skip`/`limit`), search and filter (`title`, `date`), JWT authentication with bcrypt, async SQLAlchemy 2.0 with asyncpg, 49 passing pytest tests.
- **Optional frontend:** Streamlit app (`streamlit_app.py`), deployed live.

## Run locally

```bash
pip install -r requirements.txt
cp .env.example .env              # set DATABASE_URL and SECRET_KEY
uvicorn main:app --reload         # API + Swagger at http://127.0.0.1:8000/docs
streamlit run streamlit_app.py    # frontend at http://localhost:8501
pytest                            # 49 passed
```
