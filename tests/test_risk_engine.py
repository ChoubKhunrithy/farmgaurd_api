import pytest

from src.services.advice import advice_for, kh
from src.services.openmeteo import DischargeSeries
from src.services.risk_engine import assess, level_of, trend_of


def test_dry_and_flat_is_low():
    a = assess([0, 0, 0, 0, 0, 0, 0], DischargeSeries([1000.0] * 30, [1000.0] * 7))
    assert a.level == "low" and a.score == 0 and a.trend == "steady" and a.confidence == "high"


def test_heavy_rain_and_rising_river_is_high():
    a = assess([40, 40, 40, 20, 20, 20, 20], DischargeSeries([1000.0] * 30, [1500, 1800, 2200, 2100, 2000, 1900, 1800]))
    assert a.level == "high" and a.trend == "rising"
    assert a.rain_3d_mm == 120.0 and a.river_ratio == 2.2


def test_rain_only_degrades_to_medium_confidence():
    a = assess([30, 30, 30, 0, 0, 0, 0], None)
    assert a.sources == ("open-meteo-forecast",) and a.confidence == "medium" and a.river_ratio is None
    assert a.trend == "unknown"


def test_short_history_ignores_discharge():
    a = assess([10, 10, 10, 10, 10, 10, 10], DischargeSeries([1000.0] * 3, [3000.0] * 7))
    assert a.sources == ("open-meteo-forecast",)


def test_river_only():
    a = assess(None, DischargeSeries([1000.0] * 30, [1700.0] * 7))
    assert a.sources == ("glofas-river-discharge",) and a.level == "high" and a.rain_3d_mm is None


def test_no_data_raises():
    with pytest.raises(ValueError):
        assess(None, None)
    with pytest.raises(ValueError):
        assess([], None)


def test_zero_baseline_is_ignored():
    a = assess([5] * 7, DischargeSeries([0.0] * 30, [100.0] * 7))
    assert a.sources == ("open-meteo-forecast",)


@pytest.mark.parametrize("s,lvl", [(0.0, "low"), (0.339, "low"), (0.34, "medium"), (0.669, "medium"), (0.67, "high"), (1, "high")])
def test_levels(s, lvl):
    assert level_of(s) == lvl


@pytest.mark.parametrize("r,t", [(None, "unknown"), (1.15, "rising"), (1.0, "steady"), (0.85, "falling")])
def test_trend(r, t):
    assert trend_of(r) == t


def test_khmer_digits_and_advice():
    assert kh("96 mm") == "៩៦ mm"
    a = assess([40, 40, 40, 0, 0, 0, 0], DischargeSeries([1000.0] * 30, [2000.0] * 7))
    km, en = advice_for(a, "កំពង់ចាម", "Kampong Cham", "ស្រូវ", "rice")
    assert "កំពង់ចាម" in km and "ស្រូវ" in km and "ទឹកទន្លេកំពុងឡើង" in km and "១២០" in km
    assert "High flood risk in Kampong Cham" in en and "rice" in en
