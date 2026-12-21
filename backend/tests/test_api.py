"""Fluxo ponta a ponta pela API com o provider demo e SQLite."""

from datetime import date, timedelta

from fastapi.testclient import TestClient


def _route_payload(**overrides: object) -> dict[str, object]:
    dep = date.today() + timedelta(days=30)
    payload: dict[str, object] = {
        "name": "Teste",
        "origin": "gru",
        "destination": "REC",
        "trip_type": "round_trip",
        "date_mode": "flex",
        "departure_date": dep.isoformat(),
        "return_date": (dep + timedelta(days=5)).isoformat(),
        "flex_days": 2,
        "adults": 2,
        "cabin": "ECONOMY",
        "max_stops": 1,
        "target_price": 99999,
        "frequency_per_day": 2,
    }
    payload.update(overrides)
    return payload


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"


def test_route_validation(client: TestClient) -> None:
    r = client.post("/api/routes", json=_route_payload(origin="GR"))
    assert r.status_code == 422
    r = client.post("/api/routes", json=_route_payload(destination="GRU"))
    assert r.status_code == 422
    r = client.post("/api/routes", json=_route_payload(date_mode="month", month=None))
    assert r.status_code == 422


def test_crud_search_and_history(client: TestClient) -> None:
    r = client.post("/api/routes", json=_route_payload())
    assert r.status_code == 201, r.text
    route = r.json()
    assert route["origin"] == "GRU" and route["summary"]["best_price"] is None
    rid = route["id"]

    s = client.post(f"/api/routes/{rid}/search")
    assert s.status_code == 200, s.text
    search = s.json()
    assert search["status"] == "ok" and search["offers_count"] > 0
    assert search["provider_status"]["demo"]["status"] == "ok"

    offers = client.get(f"/api/routes/{rid}/offers").json()
    assert len(offers) == search["offers_count"]
    assert offers[0]["price_total_brl"] == search["best_price"]
    assert abs(offers[0]["price_per_pax_brl"] * 2 - offers[0]["price_total_brl"]) <= 0.011
    assert {o["departure_date"] for o in offers} == {
        (date.fromisoformat(route["departure_date"]) + timedelta(days=i)).isoformat()
        for i in range(-2, 3)
    }

    search2 = client.post(f"/api/routes/{rid}/search").json()
    cmp = client.get(f"/api/routes/{rid}/comparison").json()
    assert cmp["samples"] == 2 and cmp["previous"] is not None
    assert "Histórico insuficiente" in cmp["explanation"]

    hist = client.get(f"/api/routes/{rid}/history").json()
    assert {h["source"] for h in hist} == {"demo:google_flights", "demo:kiwi", "demo:amadeus"}
    cal = client.get(f"/api/routes/{rid}/calendar").json()
    assert len(cal) == 5

    # Preço-alvo altíssimo => alerta "target" registrado no painel
    alerts = client.get(f"/api/routes/{rid}/alerts").json()
    assert any(a["kind"] == "target" for a in alerts)

    csv = client.get(f"/api/routes/{rid}/export.csv")
    assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]
    lines = csv.text.strip().splitlines()
    assert lines[0].lstrip("\ufeff").startswith("coletado_em_utc;fonte")
    assert len(lines) == 1 + search["offers_count"] + search2["offers_count"]

    listed = client.get("/api/routes").json()
    assert listed[0]["summary"]["best_price"] is not None
    assert len(listed[0]["summary"]["sparkline"]) == 2

    upd = client.put(f"/api/routes/{rid}", json=_route_payload(frequency_per_day=4))
    assert upd.json()["frequency_per_day"] == 4

    assert client.delete(f"/api/routes/{rid}").status_code == 204
    assert client.get(f"/api/routes/{rid}").status_code == 404


def test_airports_autocomplete(client: TestClient) -> None:
    r = client.get("/api/airports", params={"q": "sao paulo"}).json()
    assert {"GRU", "CGH"} <= {a["iata"] for a in r}
    assert client.get("/api/airports", params={"q": "lis"}).json()[0]["iata"] == "LIS"


def test_providers_endpoint(client: TestClient) -> None:
    names = {p["name"]: p for p in client.get("/api/providers").json()}
    assert names["demo"]["enabled"] and names["demo"]["configured"]
    assert not names["amadeus"]["configured"]


def test_multiple_origins(client: TestClient) -> None:
    r = client.post(
        "/api/routes",
        json=_route_payload(origin="GRU", extra_origins=["cgh", "VCP", "GRU"], flex_days=1),
    )
    assert r.status_code == 201, r.text
    route = r.json()
    assert route["extra_origins"] == ["CGH", "VCP"]
    s = client.post(f"/api/routes/{route['id']}/search").json()
    assert s["status"] == "ok"
    offers = client.get(f"/api/routes/{route['id']}/offers").json()
    assert {o["origin"] for o in offers} == {"GRU", "CGH", "VCP"}
    bad = client.post("/api/routes", json=_route_payload(origin="GRU", extra_origins=["REC"]))
    assert bad.status_code == 422
