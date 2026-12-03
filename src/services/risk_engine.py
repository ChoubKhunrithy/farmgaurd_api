"""Transparent, rule-based flood-risk heuristic (MVP). Thresholds are tunable and must be
calibrated against real flood events before any operational use."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median

from src.services.openmeteo import DischargeSeries

RAIN_3D_HEAVY_MM = 100.0   # 3-day rain that maps to rain score 1.0
RAIN_7D_HEAVY_MM = 200.0   # 7-day rain that maps to rain score 1.0
RATIO_FULL = 2.0           # peak discharge / 30-day median at which discharge score = 1.0
MIN_PAST_POINTS = 7        # minimum history to trust the baseline
LOW, HIGH = 0.34, 0.67


@dataclass(frozen=True)
class Assessment:
    score: float
    level: str                      # low | medium | high
    rain_3d_mm: float | None
    rain_7d_mm: float | None
    river_peak_m3s: float | None
    river_ratio: float | None
    trend: str                      # rising | steady | falling | unknown
    confidence: str                 # high | medium | low (data availability, not a statistical CI)
    sources: tuple[str, ...]
    fetched_at: str


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def level_of(score: float) -> str:
    return "high" if score >= HIGH else ("medium" if score >= LOW else "low")


def rain_score(rain: list[float]) -> tuple[float, float, float]:
    r3, r7 = sum(rain[:3]), sum(rain[:7])
    return clamp(max(r3 / RAIN_3D_HEAVY_MM, r7 / RAIN_7D_HEAVY_MM)), r3, r7


def discharge_score(d: DischargeSeries) -> tuple[float, float, float] | None:
    """Returns (score, peak, ratio) or None when the baseline is unreliable."""
    if len(d.past) < MIN_PAST_POINTS or not d.future:
        return None
    baseline = median(d.past)
    if baseline <= 0:
        return None
    peak = max(d.future)
    ratio = peak / baseline
    return clamp((ratio - 1.0) / (RATIO_FULL - 1.0)), peak, ratio


def trend_of(ratio: float | None) -> str:
    if ratio is None:
        return "unknown"
    return "rising" if ratio >= 1.15 else ("falling" if ratio <= 0.85 else "steady")


def assess(rain: list[float] | None, discharge: DischargeSeries | None) -> Assessment:
    if not rain and discharge is None:
        raise ValueError("at least one data source is required")
    scores: list[float] = []
    sources: list[str] = []
    r3 = r7 = peak = ratio = None

    if rain:
        s, r3, r7 = rain_score(rain)
        scores.append(s)
        sources.append("open-meteo-forecast")
    d = discharge_score(discharge) if discharge is not None else None
    if d is not None:
        s, peak, ratio = d
        scores.append(s)
        sources.append("glofas-river-discharge")

    score = round(sum(scores) / len(scores), 3)
    rich = (
        len(scores) == 2
        and discharge is not None
        and len(discharge.past) >= 14
        and len(discharge.future) >= 5
    )
    confidence = "high" if rich else ("medium" if scores else "low")
    return Assessment(
        score=score, level=level_of(score),
        rain_3d_mm=None if r3 is None else round(r3, 1),
        rain_7d_mm=None if r7 is None else round(r7, 1),
        river_peak_m3s=None if peak is None else round(peak, 1),
        river_ratio=None if ratio is None else round(ratio, 2),
        trend=trend_of(ratio), confidence=confidence, sources=tuple(sources),
        fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
