"""Turns a Snapshot into the public RiskOut model (shared by the risk and chat controllers)."""
from src.data.provinces import CROPS, Province
from src.models.risk import CropId, DroughtOut, RiskOut
from src.services.advice import CONF_KM, LEVEL_KM, TREND_KM, advice_for, drought_text
from src.services.openmeteo import ATTRIBUTION
from src.services.risk_service import Snapshot

DROUGHT_KM = {"low": "ទាប", "medium": "មធ្យម", "high": "ខ្ពស់", "not_assessed": "មិនវាយតម្លៃ", "unknown": "មិនដឹង"}


def to_out(p: Province, crop: CropId, s: Snapshot) -> RiskOut:
    a, d = s.assessment, s.drought
    km, en = advice_for(a, p.name_km, p.name_en, CROPS[crop], crop)
    dkm, den = drought_text(d.level, d.outlook_dry_days, p.name_km, p.name_en, CROPS[crop])
    return RiskOut(
        province_id=p.id, province_km=p.name_km, province_en=p.name_en, lat=p.lat, lon=p.lon,
        crop=crop, crop_km=CROPS[crop], level=a.level, level_km=LEVEL_KM[a.level],  # type: ignore[arg-type]
        risk_score=a.score, rain_3d_mm=a.rain_3d_mm, rain_7d_mm=a.rain_7d_mm,
        river_trend=a.trend, river_trend_km=TREND_KM[a.trend],  # type: ignore[arg-type]
        river_peak_m3s=a.river_peak_m3s, river_ratio=a.river_ratio,
        confidence=a.confidence, confidence_km=CONF_KM[a.confidence],  # type: ignore[arg-type]
        advice_km=km, advice_en=en,
        drought=DroughtOut(level=d.level, level_km=DROUGHT_KM[d.level], season=d.season,  # type: ignore[arg-type]
                           dry_streak_days=d.dry_streak_days, outlook_dry_days=d.outlook_dry_days,
                           rain_30d_mm=d.rain_30d_mm, advice_km=dkm, advice_en=den),
        sources=list(a.sources), updated_at=a.fetched_at, attribution=ATTRIBUTION)
