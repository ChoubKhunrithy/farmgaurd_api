"""Open-Meteo client (forecast + GloFAS flood). Free tier: non-commercial, attribution required."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import httpx

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
TZ_NAME = "Asia/Phnom_Penh"
CAMBODIA_TZ = timezone(timedelta(hours=7))  # no DST in Cambodia

ATTRIBUTION = [
    "Weather data by Open-Meteo.com (https://open-meteo.com), CC BY 4.0",
    "River discharge: GloFAS / Copernicus Emergency Management Service via Open-Meteo",
]


class UpstreamError(Exception):
    """Open-Meteo unreachable, rate-limited, or returned an unexpected payload."""


def today_cambodia() -> date:
    return datetime.now(CAMBODIA_TZ).date()


@dataclass(frozen=True)
class DischargeSeries:
    past: list[float]    # m3/s, days before today (up to 30)
    future: list[float]  # m3/s, today and following days (up to 7)


@dataclass(frozen=True)
class RainSeries:
    past: list[float]    # mm, days before today (up to 30)
    future: list[float]  # mm, today and following days (up to 7)


def _to_series(d: dict, key: str) -> dict[date, float]:
    try:
        out = {date.fromisoformat(t): float(v)
               for t, v in zip(d["daily"]["time"], d["daily"][key]) if v is not None}
    except (KeyError, TypeError, ValueError) as e:
        raise UpstreamError(f"unexpected response for {key}") from e
    if not out:
        raise UpstreamError(f"no values returned for {key}")
    return out


class OpenMeteoClient:
    def __init__(self, client: httpx.AsyncClient):
        self._c = client

    async def _get(self, url: str, params: dict) -> dict:
        try:
            r = await self._c.get(url, params=params)
        except httpx.HTTPError as e:
            raise UpstreamError(f"network error: {e!r}") from e
        try:
            data = r.json()
        except ValueError as e:
            raise UpstreamError(f"invalid JSON (HTTP {r.status_code})") from e
        if r.status_code != 200 or (isinstance(data, dict) and data.get("error")):
            reason = data.get("reason") if isinstance(data, dict) else None
            raise UpstreamError(f"HTTP {r.status_code}: {reason or r.text[:200]}")
        return data

    async def rain(self, lat: float, lon: float) -> RainSeries:
        """Daily precipitation (mm): 30 past days + today and the next 6 days."""
        d = await self._get(FORECAST_URL, {
            "latitude": lat, "longitude": lon, "daily": "precipitation_sum",
            "past_days": 30, "forecast_days": 7, "timezone": TZ_NAME,
        })
        try:
            times = d["daily"]["time"]
            vals = d["daily"]["precipitation_sum"]
            today = today_cambodia()
            past, future = [], []
            for t, v in zip(times, vals):
                if v is None:
                    continue
                (past if date.fromisoformat(t) < today else future).append(float(v))
        except (KeyError, TypeError, ValueError) as e:
            raise UpstreamError("unexpected forecast response") from e
        if not past and not future:
            raise UpstreamError("forecast returned no precipitation values")
        return RainSeries(past, future)

    async def archive_rain(self, lat: float, lon: float, start: date, end: date) -> dict[date, float]:
        """Observed/reanalysis daily precipitation (mm) for a past range (Historical Weather API)."""
        d = await self._get(ARCHIVE_URL, {
            "latitude": lat, "longitude": lon, "daily": "precipitation_sum",
            "start_date": start.isoformat(), "end_date": end.isoformat(), "timezone": TZ_NAME,
        })
        return _to_series(d, "precipitation_sum")

    async def discharge_range(self, lat: float, lon: float, start: date, end: date) -> dict[date, float]:
        """Daily river discharge (m3/s) for a past range (GloFAS via Flood API)."""
        d = await self._get(FLOOD_URL, {
            "latitude": lat, "longitude": lon, "daily": "river_discharge",
            "start_date": start.isoformat(), "end_date": end.isoformat(), "timezone": TZ_NAME,
        })
        return _to_series(d, "river_discharge")

    async def discharge(self, lat: float, lon: float) -> DischargeSeries:
        """River discharge (m3/s): 30 past days + today and next 6 days."""
        d = await self._get(FLOOD_URL, {
            "latitude": lat, "longitude": lon,
            "daily": "river_discharge", "past_days": 30, "forecast_days": 7,
            "timezone": TZ_NAME,
        })
        try:
            times = d["daily"]["time"]
            vals = d["daily"]["river_discharge"]
            today = today_cambodia()
            past, future = [], []
            for t, v in zip(times, vals):
                if v is None:
                    continue
                (past if date.fromisoformat(t) < today else future).append(float(v))
        except (KeyError, TypeError, ValueError) as e:
            raise UpstreamError("unexpected flood response") from e
        if not past and not future:
            raise UpstreamError("flood API returned no discharge values")
        return DischargeSeries(past, future)
