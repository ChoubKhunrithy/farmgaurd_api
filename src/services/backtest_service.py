"""Replay ("what would the alert have said on day D?") over a past period.

HONESTY NOTE: the replay feeds the model observed/reanalysis data for the next 7 days as a stand-in for a real
forecast, so it is optimistic. It also has no ground truth; pass `event` (a documented flood date) to measure lead time.
"""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

from src.data.provinces import Province
from src.services.openmeteo import DischargeSeries, OpenMeteoClient, UpstreamError
from src.services.risk_engine import assess

MAX_DAYS = 120
RANK = {"low": 0, "medium": 1, "high": 2}
NOTE = ("Replay uses observed rain and GloFAS discharge for the next 7 days as a proxy for a forecast, so skill is "
        "optimistic. Thresholds are uncalibrated heuristics. Compare against documented events before claiming accuracy.")


async def run(om: OpenMeteoClient, p: Province, start: date, end: date, event: date | None = None) -> dict:
    if end < start:
        raise ValueError("end must not be before start")
    if (end - start).days + 1 > MAX_DAYS:
        raise ValueError(f"range too long (max {MAX_DAYS} days)")
    lo, hi = start - timedelta(days=30), end + timedelta(days=7)
    rain_r, dis_r = await asyncio.gather(
        om.archive_rain(p.lat, p.lon, lo, hi), om.discharge_range(p.lat, p.lon, lo, hi), return_exceptions=True)
    rain = None if isinstance(rain_r, BaseException) else rain_r
    dis = None if isinstance(dis_r, BaseException) else dis_r
    if rain is None and dis is None:
        raise UpstreamError(f"rain: {rain_r}; river: {dis_r}")

    points = []
    for i in range((end - start).days + 1):
        d = start + timedelta(days=i)
        r_future = [rain[d + timedelta(days=k)] for k in range(7) if rain and (d + timedelta(days=k)) in rain] if rain else []
        past = [dis[d - timedelta(days=k)] for k in range(30, 0, -1) if dis and (d - timedelta(days=k)) in dis] if dis else []
        fut = [dis[d + timedelta(days=k)] for k in range(7) if dis and (d + timedelta(days=k)) in dis] if dis else []
        try:
            a = assess(r_future if len(r_future) >= 3 else None, DischargeSeries(past, fut) if (past or fut) else None)
        except ValueError:
            continue
        points.append({"date": d.isoformat(), "score": a.score, "level": a.level, "rain_3d_mm": a.rain_3d_mm,
                       "river_ratio": a.river_ratio, "sources": list(a.sources)})

    counts = {"low": 0, "medium": 0, "high": 0}
    for pt in points:
        counts[pt["level"]] += 1

    def first(level_min: str, until: date | None = None) -> str | None:
        for pt in points:
            if RANK[pt["level"]] >= RANK[level_min] and (until is None or date.fromisoformat(pt["date"]) <= until):
                return pt["date"]
        return None

    summary = {
        "days_evaluated": len(points), "days_by_level": counts,
        "max_score": max((pt["score"] for pt in points), default=None),
        "first_medium_date": first("medium"), "first_high_date": first("high"),
    }
    if event is not None:
        fm, fh = first("medium", event), first("high", event)
        summary["event"] = {
            "date": event.isoformat(),
            "lead_days_medium": (event - date.fromisoformat(fm)).days if fm else None,
            "lead_days_high": (event - date.fromisoformat(fh)).days if fh else None,
        }
    return {"province_id": p.id, "start": start.isoformat(), "end": end.isoformat(),
            "points": points, "summary": summary, "note": NOTE}
