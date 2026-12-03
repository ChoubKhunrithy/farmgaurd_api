"""Farmer ground reports. Public: create + list VERIFIED. Admin (JWT): list any status + moderate."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials

from src.config.database import db
from src.controllers.risk import province_or_404
from src.depends.security import bearer_scheme, get_current_admin
from src.models.report import STATUSES, ReportIn, ReportOut

router = APIRouter()


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("", status_code=201)
async def create_report(request: Request, body: ReportIn) -> dict:
    province_or_404(body.province_id)
    if not request.app.state.report_limit.allow(_ip(request)):
        raise HTTPException(429, detail="Too many reports, try again later")
    rid = await run_in_threadpool(
        db.create_report, body.province_id, body.kind, body.severity, body.note, body.lat, body.lon)
    return {"id": rid, "status": "pending", "message": "Thank you. Reports are shown after verification."}


@router.get("", response_model=list[ReportOut])
async def list_reports(
    status: str = "verified",
    province_id: str | None = None,
    limit: int = 100,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> list[dict]:
    if status not in STATUSES:
        raise HTTPException(422, detail=f"status must be one of {STATUSES}")
    if status != "verified":
        get_current_admin(credentials)  # moderation views need a valid admin token
    if province_id:
        province_or_404(province_id)
    return await run_in_threadpool(db.list_reports, status, province_id, limit)


@router.patch("/{report_id}")
async def set_report_status(
    report_id: str,
    status: Literal["verified", "rejected", "pending"],
    _admin: dict = Depends(get_current_admin),
) -> dict:
    ok = await run_in_threadpool(db.set_report_status, report_id, status)
    if not ok:
        raise HTTPException(404, detail="Report not found")
    return {"id": report_id, "status": status}
