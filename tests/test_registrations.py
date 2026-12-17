"""Tests for event registrations and their business rules."""

import pytest


def employee(n: int) -> dict:
    """Build a valid registration body for employee number ``n``."""
    return {"employee_name": f"Employee {n}", "employee_email": f"employee{n}@acme.com"}


async def test_register_for_event_returns_201(client, created_event):
    response = await client.post(f"/events/{created_event['id']}/registrations", json=employee(1))
    assert response.status_code == 201
    body = response.json()
    assert body["event_id"] == created_event["id"]
    assert body["employee_email"] == "employee1@acme.com"


async def test_list_registrations(client, created_event):
    url = f"/events/{created_event['id']}/registrations"
    await client.post(url, json=employee(1))
    await client.post(url, json=employee(2))
    response = await client.get(url)
    assert response.status_code == 200
    assert [r["employee_email"] for r in response.json()] == ["employee1@acme.com", "employee2@acme.com"]


async def test_list_registrations_pagination(client, created_event):
    url = f"/events/{created_event['id']}/registrations"
    await client.post(url, json=employee(1))
    await client.post(url, json=employee(2))
    page = (await client.get(f"{url}?skip=1&limit=1")).json()
    assert [r["employee_email"] for r in page] == ["employee2@acme.com"]


async def test_duplicate_registration_returns_409(client, created_event):
    url = f"/events/{created_event['id']}/registrations"
    assert (await client.post(url, json=employee(1))).status_code == 201
    response = await client.post(url, json=employee(1))
    assert response.status_code == 409
    assert "already registered" in response.json()["detail"]


async def test_duplicate_check_ignores_email_case(client, created_event):
    url = f"/events/{created_event['id']}/registrations"
    await client.post(url, json=employee(1))
    response = await client.post(url, json={"employee_name": "Same", "employee_email": "EMPLOYEE1@ACME.COM"})
    assert response.status_code == 409


async def test_registration_beyond_capacity_returns_409(client, created_event):
    # created_event has max_capacity = 2
    url = f"/events/{created_event['id']}/registrations"
    assert (await client.post(url, json=employee(1))).status_code == 201
    assert (await client.post(url, json=employee(2))).status_code == 201
    response = await client.post(url, json=employee(3))
    assert response.status_code == 409
    assert "full" in response.json()["detail"]


async def test_register_for_missing_event_returns_404(client):
    response = await client.post("/events/9999/registrations", json=employee(1))
    assert response.status_code == 404


async def test_list_registrations_for_missing_event_returns_404(client):
    assert (await client.get("/events/9999/registrations")).status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"employee_name": "No Email"},
        {"employee_email": "no.name@acme.com"},
        {"employee_name": "", "employee_email": "a@acme.com"},
        {"employee_name": "Bad Email", "employee_email": "not-an-email"},
    ],
)
async def test_invalid_registration_data_returns_422(client, created_event, body):
    response = await client.post(f"/events/{created_event['id']}/registrations", json=body)
    assert response.status_code == 422


async def test_cancel_registration_frees_a_seat(client, created_event):
    url = f"/events/{created_event['id']}/registrations"
    first = (await client.post(url, json=employee(1))).json()
    await client.post(url, json=employee(2))  # event is now full

    assert (await client.delete(f"/registrations/{first['id']}")).status_code == 204
    # A seat is free again, so a new employee can register.
    assert (await client.post(url, json=employee(3))).status_code == 201


async def test_cancel_missing_registration_returns_404(client):
    assert (await client.delete("/registrations/9999")).status_code == 404


async def test_cannot_reduce_capacity_below_registrations(client, auth_headers, created_event):
    url = f"/events/{created_event['id']}/registrations"
    await client.post(url, json=employee(1))
    await client.post(url, json=employee(2))
    response = await client.put(f"/events/{created_event['id']}", json={"max_capacity": 1}, headers=auth_headers)
    assert response.status_code == 409


async def test_deleting_event_removes_its_registrations(client, auth_headers, created_event):
    url = f"/events/{created_event['id']}/registrations"
    registration = (await client.post(url, json=employee(1))).json()
    await client.delete(f"/events/{created_event['id']}", headers=auth_headers)
    # The registration was removed together with its event (ON DELETE CASCADE).
    assert (await client.delete(f"/registrations/{registration['id']}")).status_code == 404
