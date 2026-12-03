"""Replay of a past period (see services/backtest_service.py for the honesty note)."""
from datetime import date

from fastapi import APIRouter, HTTPException, Request

from src.controllers.risk import province_or_404
from src.services import backtest_service
from src.services.openmeteo import UpstreamError

router = APIRouter()


@router.get("/{province_id}")
async def run_backtest(request: Request, province_id: str, start: date, end: date, event: date | None = None) -> dict:
    p = province_or_404(province_id)
    try:
        return await backtest_service.run(request.app.state.service.om, p, start, end, event)
    except ValueError as e:
        raise HTTPException(422, detail=str(e)) from e
    except UpstreamError as e:
        raise HTTPException(503, detail=f"Open-Meteo unavailable: {str(e)[:300]}") from e
