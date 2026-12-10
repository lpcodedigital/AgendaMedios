"""Pruebas del endpoint técnico de salud."""


def test_health_returns_ok(client):
    response = client.get("/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response["Content-Type"].startswith("application/json")


def test_health_rejects_non_get(client):
    assert client.post("/health/").status_code == 405
    assert client.put("/health/").status_code == 405


def test_health_does_not_expose_extra_details(client):
    payload = client.get("/health/").json()

    assert set(payload) == {"status"}
    assert "version" not in payload
    assert "debug" not in payload
    assert "database" not in payload


def test_health_stays_public_while_operational_routes_are_protected(client):
    assert client.get("/health/").status_code == 200
    assert client.get("/accounts/").status_code == 302
