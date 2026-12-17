# AI Usage Documentation

As the course AI Usage Policy requires, this file documents how AI tools were used in this assignment.

## Tools & models

| Item | Details |
|---|---|
| Tool | Claude (Anthropic), claude.ai web app / Claude in Chrome side panel |
| Model | Claude Opus 5.5 |
| Configuration | Default settings. Claude used its own sandboxed workspace to write the code, run the pytest suite and test against a local PostgreSQL 16 server. |
| Date | 17 December 2026 |

## How AI was used

- Generating the initial project code (`db.py`, `models.py`, `schemas.py`, `services.py`, `main.py`), the pytest suite, `README.md` and this file, from the assignment brief (PDF) and grading rubric (XLSX).
- Running the tests (49 passed) and a manual end-to-end check against PostgreSQL.
- Setting up the Git feature-branch history.
- Building the optional Streamlit frontend and deployment instructions.

## What I did myself

> _Fill this in honestly before submitting. For example:_
> - Read and understood every file. I can explain the async session, the service-layer exceptions, the `SELECT ... FOR UPDATE` capacity lock, the JWT flow and the validators.
> - Set up PostgreSQL locally, ran the API and tested every endpoint in Swagger UI (screenshots in `docs/screenshots/`).
> - Changes I made after reviewing the code: …
> - Pushed the repository to GitHub and recorded the demo video.

## Prompts

1. Uploaded `Assignment-03-Corporate-Event-Management-FastAPI.pdf` and `Assignment-03-Grading-Rubric-FastAPI.xlsx` along with the assignment announcement text, and asked: _"make this assignment as its instruction given"_
2. _"live on stream lit"_: AI added the Streamlit frontend (`streamlit_app.py`) and deployment notes.
3. _(Add any further prompts you use, e.g. asking for explanations of the code.)_

## Chat history

Full chat history: _<paste the share link of the Claude conversation here, or attach an exported PDF of the chat>_
