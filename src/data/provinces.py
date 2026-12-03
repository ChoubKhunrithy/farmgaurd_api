"""Static reference data. Add provinces here; nothing else needs to change."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Province:
    id: str
    name_km: str
    name_en: str
    lat: float  # provincial capital, approximate
    lon: float


PROVINCES: tuple[Province, ...] = (
    Province("kampong-cham", "កំពង់ចាម", "Kampong Cham", 11.9934, 105.4635),
    Province("prey-veng", "ព្រៃវែង", "Prey Veng", 11.4868, 105.3253),
    Province("kratie", "ក្រចេះ", "Kratie", 12.4880, 106.0188),
    Province("kandal", "កណ្តាល", "Kandal", 11.4833, 104.9500),
    Province("battambang", "បាត់ដំបង", "Battambang", 13.0957, 103.2022),
    Province("siem-reap", "សៀមរាប", "Siem Reap", 13.3671, 103.8448),
)
BY_ID: dict[str, Province] = {p.id: p for p in PROVINCES}

CROPS: dict[str, str] = {
    "rice": "ស្រូវ",
    "maize": "ពោត",
    "cassava": "ដំឡូងមី",
    "vegetables": "បន្លែ",
}
