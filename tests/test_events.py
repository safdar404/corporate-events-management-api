"""Tests for event CRUD, validation, pagination and filtering."""

import pytest


async def test_create_event_returns_201(client, auth_headers, event_payload):
    response = await client.post("/events", json=event_payload, headers=auth_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["title"] == event_payload["title"]
    assert body["max_capacity"] == 2


async def test_list_events(client, created_event):
    response = await client.get("/events")
    assert response.status_code == 200
    assert [event["id"] for event in response.json()] == [created_event["id"]]


async def test_get_event_by_id(client, created_event):
    response = await client.get(f"/events/{created_event['id']}")
    assert response.status_code == 200
    assert response.json()["location"] == "Conference Room B"


async def test_get_missing_event_returns_404(client):
    response = await client.get("/events/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Event with id 9999 was not found"


async def test_update_event(client, auth_headers, created_event):
    response = await client.put(
        f"/events/{created_event['id']}", json={"title": "Updated Title", "max_capacity": 50}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Title"
    assert response.json()["max_capacity"] == 50
    # Fields that were not sent stay the same.
    assert response.json()["location"] == created_event["location"]


async def test_update_missing_event_returns_404(client, auth_headers):
    response = await client.put("/events/9999", json={"title": "X"}, headers=auth_headers)
    assert response.status_code == 404


async def test_delete_event_returns_204_then_404(client, auth_headers, created_event):
    response = await client.delete(f"/events/{created_event['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert (await client.get(f"/events/{created_event['id']}")).status_code == 404


async def test_delete_missing_event_returns_404(client, auth_headers):
    assert (await client.delete("/events/9999", headers=auth_headers)).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"title": ""},  # empty title
        {"title": "   "},  # whitespace-only title
        {"max_capacity": 0},  # capacity must be > 0
        {"max_capacity": -5},
        {"event_date": "not-a-date"},  # invalid date
        {"event_date": "2020-01-01T10:00:00Z"},  # date in the past
    ],
)
async def test_create_event_invalid_data_returns_422(client, auth_headers, event_payload, changes):
    response = await client.post("/events", json={**event_payload, **changes}, headers=auth_headers)
    assert response.status_code == 422


@pytest.mark.parametrize("missing_field", ["title", "event_date", "location", "max_capacity"])
async def test_create_event_missing_required_field_returns_422(client, auth_headers, event_payload, missing_field):
    event_payload.pop(missing_field)
    response = await client.post("/events", json=event_payload, headers=auth_headers)
    assert response.status_code == 422


async def test_update_with_invalid_capacity_returns_422(client, auth_headers, created_event):
    response = await client.put(f"/events/{created_event['id']}", json={"max_capacity": 0}, headers=auth_headers)
    assert response.status_code == 422


async def _create_many(client, headers, items):
    """Helper: create several events from (title, date) pairs."""
    for title, date in items:
        payload = {"title": title, "event_date": date, "location": "HQ", "max_capacity": 10}
        assert (await client.post("/events", json=payload, headers=headers)).status_code == 201


async def test_pagination_skip_and_limit(client, auth_headers):
    await _create_many(client, auth_headers, [(f"Event {i}", f"2030-01-{i:02d}T09:00:00Z") for i in range(1, 6)])
    page = (await client.get("/events?skip=1&limit=2")).json()
    assert [event["title"] for event in page] == ["Event 2", "Event 3"]


async def test_pagination_limit_bounds_are_validated(client):
    assert (await client.get("/events?limit=0")).status_code == 422
    assert (await client.get("/events?limit=1000")).status_code == 422
    assert (await client.get("/events?skip=-1")).status_code == 422


async def test_filter_by_title_is_case_insensitive_and_partial(client, auth_headers):
    await _create_many(
        client,
        auth_headers,
        [("Python Basics", "2030-02-01T09:00:00Z"), ("Team Lunch", "2030-02-02T09:00:00Z"),
         ("Advanced python", "2030-02-03T09:00:00Z")],
    )
    titles = [event["title"] for event in (await client.get("/events?title=PYTHON")).json()]
    assert titles == ["Python Basics", "Advanced python"]


async def test_filter_by_date(client, auth_headers):
    await _create_many(
        client,
        auth_headers,
        [("Morning", "2030-03-10T08:00:00Z"), ("Evening", "2030-03-10T20:00:00Z"), ("Next day", "2030-03-11T08:00:00Z")],
    )
    titles = [event["title"] for event in (await client.get("/events?date=2030-03-10")).json()]
    assert titles == ["Morning", "Evening"]


async def test_filters_combine_with_pagination(client, auth_headers):
    await _create_many(
        client,
        auth_headers,
        [("Python A", "2030-04-01T08:00:00Z"), ("Python B", "2030-04-01T10:00:00Z"), ("Other", "2030-04-01T12:00:00Z")],
    )
    page = (await client.get("/events?title=python&date=2030-04-01&skip=1&limit=5")).json()
    assert [event["title"] for event in page] == ["Python B"]
