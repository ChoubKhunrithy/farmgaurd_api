import pytest

from src.services.drought import assess_drought
from src.services.openmeteo import RainSeries


def test_dry_season_is_not_assessed_even_with_no_rain():
    d = assess_drought(RainSeries([0.0] * 30, [0.0] * 7), month=1)
    assert d.level == "not_assessed" and d.season == "dry" and d.dry_streak_days == 30 and d.outlook_dry_days == 37


@pytest.mark.parametrize("past,future,level", [
    ([5.0] * 30, [5.0] * 7, "low"),
    ([5.0] * 16 + [0.0] * 14, [0.5] * 7, "high"),      # 14 + 7 = 21
    ([5.0] * 20 + [0.0] * 10, [0.2] * 4 + [9.0] * 3, "medium"),  # 10 + 4 = 14
    ([5.0] * 20 + [0.0] * 10, [0.2] * 3 + [9.0] * 4, "low"),     # 10 + 3 = 13
])
def test_rainy_season_levels(past, future, level):
    assert assess_drought(RainSeries(past, future), month=7).level == level


def test_streak_stops_at_first_wet_day_and_totals():
    d = assess_drought(RainSeries([3.0, 0.0, 0.0, 2.5, 0.4, 0.0], [0.0, 8.0]), month=6)
    assert d.dry_streak_days == 2 and d.outlook_dry_days == 3 and d.rain_30d_mm == 5.9


def test_unknown_without_history():
    assert assess_drought(None, 7).level == "unknown"
    assert assess_drought(RainSeries([], [1.0]), 7).level == "unknown"
