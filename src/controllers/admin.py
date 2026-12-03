"""Admin-only overview numbers for the dashboard."""
from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from src.config.database import db
from src.data.provinces import PROVINCES
from src.depends.security import get_current_admin

router = APIRouter()


@router.get("/stats")
async def stats(_admin: dict = Depends(get_current_admin)) -> dict:
    reports = await run_in_threadpool(db.count_reports_by_status)
    subs = await run_in_threadpool(db.count_subs)
    return {"provinces": len(PROVINCES), "reports": reports, "telegram_subscribers": subs}
