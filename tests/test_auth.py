"""Tests for registration, login and route protection (JWT)."""

USER = {"email": "ali@acme.com", "full_name": "Ali Raza", "password": "StrongPass123"}


async def test_register_user_returns_201_without_password(client):
    response = await client.post("/auth/register", json=USER)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "ali@acme.com"
    assert "password" not in body and "hashed_password" not in body


async def test_register_duplicate_email_returns_409(client):
    await client.post("/auth/register", json=USER)
    response = await client.post("/auth/register", json={**USER, "email": "ALI@acme.com"})
    assert response.status_code == 409


async def test_register_short_password_returns_422(client):
    response = await client.post("/auth/register", json={**USER, "password": "123"})
    assert response.status_code == 422


async def test_login_success_returns_bearer_token(client):
    await client.post("/auth/register", json=USER)
    response = await client.post("/auth/login", data={"username": USER["email"], "password": USER["password"]})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


async def test_login_wrong_password_returns_401(client):
    await client.post("/auth/register", json=USER)
    response = await client.post("/auth/login", data={"username": USER["email"], "password": "WrongPass999"})
    assert response.status_code == 401


async def test_me_returns_current_user(client, auth_headers):
    response = await client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["full_name"] == "Muhammad Safdar"


async def test_protected_routes_without_token_return_401(client, created_event, event_payload):
    event_id = created_event["id"]
    assert (await client.post("/events", json=event_payload)).status_code == 401
    assert (await client.put(f"/events/{event_id}", json={"title": "New"})).status_code == 401
    assert (await client.delete(f"/events/{event_id}")).status_code == 401


async def test_invalid_token_returns_401(client, event_payload):
    headers = {"Authorization": "Bearer not-a-real-token"}
    response = await client.post("/events", json=event_payload, headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_reading_events_is_public(client, created_event):
    assert (await client.get("/events")).status_code == 200
    assert (await client.get(f"/events/{created_event['id']}")).status_code == 200
