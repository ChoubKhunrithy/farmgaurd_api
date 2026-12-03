from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from src.main import create_app
from src.services.openmeteo import today_cambodia


def flood_payload(peak=2000.0, base=1000.0):
    today = today_cambodia()
    days = [today + timedelta(days=i) for i in range(-30, 7)]
    vals = [base if d < today else peak for d in days]
    return {"daily": {"time": [d.isoformat() for d in days], "river_discharge": vals}}


def forecast_payload(rain=(40, 40, 40, 10, 10, 10, 10), past=5.0):
    today = today_cambodia()
    days = [today + timedelta(days=i) for i in range(-30, 7)]
    vals = [past] * 30 + list(rain)
    return {"daily": {"time": [d.isoformat() for d in days], "precipitation_sum": vals}}


def make_client(handler):
    calls = []

    def wrapped(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return handler(req)

    app = create_app(transport=httpx.MockTransport(wrapped), cache_ttl=60)
    return TestClient(app), calls


def ok_handler(req):
    return httpx.Response(200, json=flood_payload() if "flood-api" in req.url.host else forecast_payload())


def test_health_and_provinces():
    c, _ = make_client(ok_handler)
    with c:
        assert c.get("/health").json() == {"status": "ok"}
        p = c.get("/api/v1/provinces").json()
        assert len(p) == 6 and p[0]["id"] == "kampong-cham"


def test_risk_one_high_with_correct_upstream_params():
    c, calls = make_client(ok_handler)
    with c:
        r = c.get("/api/v1/risk/kampong-cham?crop=rice")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["level"] == "high" and j["river_trend"] == "rising" and j["confidence"] == "high"
    assert j["rain_3d_mm"] == 120.0 and j["sources"] == ["open-meteo-forecast", "glofas-river-discharge"]
    assert "កំពង់ចាម" in j["advice_km"] and j["attribution"][0].startswith("Weather data by Open-Meteo.com")
    hosts = {x.url.host for x in calls}
    assert hosts == {"api.open-meteo.com", "flood-api.open-meteo.com"}
    q = {x.url.host: dict(x.url.params) for x in calls}
    assert q["flood-api.open-meteo.com"]["daily"] == "river_discharge"
    assert q["flood-api.open-meteo.com"]["past_days"] == "30"
    assert q["api.open-meteo.com"]["daily"] == "precipitation_sum" and q["api.open-meteo.com"]["past_days"] == "30"
    assert q["api.open-meteo.com"]["latitude"] == "11.9934"


def test_all_provinces_cached_second_call_makes_no_upstream_requests():
    c, calls = make_client(ok_handler)
    with c:
        r = c.get("/api/v1/risk")
        n = len(calls)
        r2 = c.get("/api/v1/risk?crop=cassava")
        r3 = c.get("/api/v1/risk/kratie")
    assert r.status_code == 200 and len(r.json()["items"]) == 6 and r.json()["errors"] == []
    assert n == 12 and len(calls) == 12  # 6 provinces x 2 APIs, then served from cache
    assert r2.json()["items"][0]["crop"] == "cassava" and r3.status_code == 200


def test_flood_api_down_degrades_to_rain_only():
    def h(req):
        if "flood-api" in req.url.host:
            return httpx.Response(400, json={"error": True, "reason": "no data"})
        return httpx.Response(200, json=forecast_payload())
    c, _ = make_client(h)
    with c:
        j = c.get("/api/v1/risk/kandal").json()
    assert j["sources"] == ["open-meteo-forecast"] and j["confidence"] == "medium"
    assert j["river_trend"] == "unknown" and j["river_peak_m3s"] is None


def test_both_down_returns_503_and_is_not_cached():
    state = {"down": True}

    def h(req):
        return httpx.Response(429, json={"error": True, "reason": "rate limit"}) if state["down"] else ok_handler(req)
    c, _ = make_client(h)
    with c:
        assert c.get("/api/v1/risk/kandal").status_code == 503
        assert c.get("/api/v1/risk").status_code == 503
        state["down"] = False
        assert c.get("/api/v1/risk/kandal").status_code == 200


def test_network_error_is_handled():
    def h(req):
        raise httpx.ConnectError("boom")
    c, _ = make_client(h)
    with c:
        assert c.get("/api/v1/risk/siem-reap").status_code == 503


def test_validation_errors():
    c, _ = make_client(ok_handler)
    with c:
        assert c.get("/api/v1/risk/nowhere").status_code == 404
        assert c.get("/api/v1/risk/kandal?crop=banana").status_code == 422


def test_partial_failure_in_list():
    def h(req):
        if req.url.params.get("latitude") == "13.0957":  # Battambang fails entirely
            return httpx.Response(500, text="oops")
        return ok_handler(req)
    c, _ = make_client(h)
    with c:
        j = c.get("/api/v1/risk").json()
    assert len(j["items"]) == 5 and j["errors"][0]["province_id"] == "battambang"
