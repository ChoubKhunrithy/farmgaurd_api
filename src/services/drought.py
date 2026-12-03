"""Dry-spell indicator (heuristic). Only assessed in the rainy season; in the dry season little rain is normal."""
from __future__ import annotations

from dataclasses import dataclass

from src.services.openmeteo import RainSeries

RAINY_MONTHS = frozenset({5, 6, 7, 8, 9, 10})  # approximate Cambodian monsoon season
DRY_DAY_MM = 1.0       # a day below this is "dry"
MEDIUM_DAYS = 14       # dry days (past streak + dry days ahead) for medium
HIGH_DAYS = 21         # ... for high


@dataclass(frozen=True)
class DroughtAssessment:
    level: str                  # low | medium | high | not_assessed | unknown
    dry_streak_days: int | None  # consecutive dry days up to yesterday
    outlook_dry_days: int | None  # streak + dry days at the start of the forecast
    rain_30d_mm: float | None
    season: str                 # rainy | dry


def _trailing_dry(values: list[float]) -> int:
    n = 0
    for v in reversed(values):
        if v >= DRY_DAY_MM:
            break
        n += 1
    return n


def _leading_dry(values: list[float]) -> int:
    n = 0
    for v in values:
        if v >= DRY_DAY_MM:
            break
        n += 1
    return n


def assess_drought(rain: RainSeries | None, month: int) -> DroughtAssessment:
    season = "rainy" if month in RAINY_MONTHS else "dry"
    if rain is None or not rain.past:
        return DroughtAssessment("unknown", None, None, None, season)
    streak = _trailing_dry(rain.past)
    outlook = streak + _leading_dry(rain.future)
    total = round(sum(rain.past), 1)
    if season == "dry":
        level = "not_assessed"
    else:
        level = "high" if outlook >= HIGH_DAYS else ("medium" if outlook >= MEDIUM_DAYS else "low")
    return DroughtAssessment(level, streak, outlook, total, season)
