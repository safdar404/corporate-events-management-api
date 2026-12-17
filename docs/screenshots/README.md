# Swagger UI screenshots

Screenshots of successful API tests in Swagger UI (`http://127.0.0.1:8000/docs`):

| # | File | Shows |
|---|---|---|
| 1 | `01-docs-overview.png` | All endpoints grouped by tag |
| 2 | `02-auth-register.png` | `POST /auth/register` → 201 |
| 3 | `03-auth-login-authorize.png` | Login / Authorize dialog → token |
| 4 | `04-create-event.png` | `POST /events` → 201 |
| 5 | `05-list-events-filters.png` | `GET /events?title=python&skip=0&limit=10` → 200 |
| 6 | `06-get-event.png` | `GET /events/{id}` → 200 |
| 7 | `07-update-event.png` | `PUT /events/{id}` → 200 |
| 8 | `08-register.png` | `POST /events/{id}/registrations` → 201 |
| 9 | `09-duplicate-409.png` | Duplicate registration → 409 |
| 10 | `10-capacity-409.png` | Event full → 409 |
| 11 | `11-list-registrations.png` | `GET /events/{id}/registrations` → 200 |
| 12 | `12-cancel-registration.png` | `DELETE /registrations/{id}` → 204 |
| 13 | `13-validation-422.png` | Invalid event body → 422 |
| 14 | `14-unauthorized-401.png` | `POST /events` without token → 401 |
| 15 | `15-delete-event.png` | `DELETE /events/{id}` → 204, then `GET` → 404 |
| 16 | `16-pytest-results.png` | Terminal: `pytest` → 49 passed |
