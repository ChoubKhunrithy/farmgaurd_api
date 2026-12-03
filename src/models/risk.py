from typing import Literal

from pydantic import BaseModel

CropId = Literal["rice", "maize", "cassava", "vegetables"]


class DroughtOut(BaseModel):
    level: Literal["low", "medium", "high", "not_assessed", "unknown"]
    level_km: str
    season: Literal["rainy", "dry"]
    dry_streak_days: int | None
    outlook_dry_days: int | None
    rain_30d_mm: float | None
    advice_km: str
    advice_en: str


class RiskOut(BaseModel):
    province_id: str
    province_km: str
    province_en: str
    lat: float
    lon: float
    crop: CropId
    crop_km: str
    level: Literal["low", "medium", "high"]
    level_km: str
    risk_score: float
    rain_3d_mm: float | None
    rain_7d_mm: float | None
    river_trend: Literal["rising", "steady", "falling", "unknown"]
    river_trend_km: str
    river_peak_m3s: float | None
    river_ratio: float | None
    confidence: Literal["high", "medium", "low"]
    confidence_km: str
    advice_km: str
    advice_en: str
    drought: DroughtOut
    sources: list[str]
    updated_at: str
    attribution: list[str]


class RiskList(BaseModel):
    items: list[RiskOut]
    errors: list[dict[str, str]]
