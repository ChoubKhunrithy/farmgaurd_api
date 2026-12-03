"""Public risk endpoints: provinces, risk for all provinces, risk for one province."""
import asyncio

from fastapi import APIRouter, HTTPException, Request

from src.data.provinces import BY_ID, PROVINCES, Province
from src.models.risk import CropId, RiskList, RiskOut
from src.services.openmeteo import UpstreamError
from src.services.risk_presenter import to_out

router = APIRouter()


def province_or_404(pid: str) -> Province:
    p = BY_ID.get(pid)
    if p is None:
        raise HTTPException(404, detail=f"Unknown province \x27{pid}\x27")
    return p


@router.get("/provinces")
async def list_provinces() -> list[dict]:
    return [{"id": p.id, "name_km": p.name_km, "name_en": p.name_en, "lat": p.lat, "lon": p.lon} for p in PROVINCES]


@router.get("/risk", response_model=RiskList)
async def risk_all(request: Request, crop: CropId = "rice") -> RiskList:
    svc = request.app.state.service
    results = await asyncio.gather(*(svc.snapshot(p) for p in PROVINCES), return_exceptions=True)
    items, errors = [], []
    for p, r in zip(PROVINCES, results):
        if isinstance(r, BaseException):
            errors.append({"province_id": p.id, "reason": str(r)[:300]})
        else:
            items.append(to_out(p, crop, r))
    if not items:
        raise HTTPException(503, detail={"message": "Open-Meteo unavailable", "errors": errors})
    return RiskList(items=items, errors=errors)


@router.get("/risk/{province_id}", response_model=RiskOut)
async def risk_one(request: Request, province_id: str, crop: CropId = "rice") -> RiskOut:
    p = province_or_404(province_id)
    try:
        return to_out(p, crop, await request.app.state.service.snapshot(p))
    except UpstreamError as e:
        raise HTTPException(503, detail=f"Open-Meteo unavailable: {str(e)[:300]}") from e
