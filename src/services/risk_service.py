"""Shared risk service used by the API and the Telegram bot (one cache, one set of rules)."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass

from src.services.cache import TTLCache
from src.data.provinces import Province
from src.services.drought import DroughtAssessment, assess_drought
from src.services.openmeteo import DischargeSeries, OpenMeteoClient, RainSeries, UpstreamError, today_cambodia
from src.services.risk_engine import Assessment, assess


@dataclass(frozen=True)
class Snapshot:
    assessment: Assessment
    drought: DroughtAssessment


class RiskService:
    def __init__(self, om: OpenMeteoClient, ttl_seconds: float):
        self.om = om
        self._cache: TTLCache[Snapshot] = TTLCache(ttl_seconds)

    async def snapshot(self, p: Province) -> Snapshot:
        async def load() -> Snapshot:
            rain_r, dis_r = await asyncio.gather(
                self.om.rain(p.lat, p.lon), self.om.discharge(p.lat, p.lon), return_exceptions=True)
            rain: RainSeries | None = None if isinstance(rain_r, BaseException) else rain_r
            dis: DischargeSeries | None = None if isinstance(dis_r, BaseException) else dis_r
            future = (rain.future or None) if rain else None
            if future is None and dis is None:
                raise UpstreamError(f"rain: {rain_r}; river: {dis_r}")
            return Snapshot(assess(future, dis), assess_drought(rain, today_cambodia().month))

        return await self._cache.get_or_set(p.id, load)
