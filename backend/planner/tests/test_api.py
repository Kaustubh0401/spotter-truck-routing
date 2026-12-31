import pytest
from rest_framework.test import APIClient

from planner.services import PlannerError


@pytest.fixture
def client():
    return APIClient()


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_plan_rejects_bad_spacing(client):
    response = client.post(
        "/api/plan",
        {
            "origin": "Chicago, IL",
            "destination": "Denver, CO",
            "departure": "2027-01-01T08:00:00Z",
            "load_lb": 35000,
            "spacing_mi": 15,
        },
        format="json",
    )
    assert response.status_code == 400


def test_plan_surfaces_planner_error(client, monkeypatch):
    def boom(**kwargs):
        raise PlannerError('Could not find "Nowhere".')

    monkeypatch.setattr("planner.views.build_plan", boom)
    response = client.post(
        "/api/plan",
        {
            "origin": "Nowhere",
            "destination": "Denver, CO",
            "departure": "2027-01-01T08:00:00Z",
            "load_lb": 35000,
            "spacing_mi": 25,
        },
        format="json",
    )
    assert response.status_code == 400
    assert "Could not find" in response.json()["error"]
