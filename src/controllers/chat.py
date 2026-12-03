"""Grounded Khmer assistant (answers only from our risk data)."""
from fastapi import APIRouter, HTTPException, Request

from src.controllers.risk import province_or_404
from src.models.chat import ChatIn, ChatOut
from src.services.llm_service import SYSTEM, build_user_prompt
from src.services.openmeteo import UpstreamError
from src.services.risk_presenter import to_out

router = APIRouter()

CONTEXT_FIELDS = {"province_en", "province_km", "crop", "level", "risk_score", "rain_3d_mm", "rain_7d_mm",
                  "river_trend", "river_ratio", "confidence", "advice_en", "drought", "updated_at"}


@router.post("", response_model=ChatOut)
async def chat(request: Request, body: ChatIn) -> ChatOut:
    p = province_or_404(body.province_id)
    st = request.app.state
    if st.llm is None:
        raise HTTPException(503, detail="Chat is not configured (set ANTHROPIC_API_KEY)")
    ip = request.client.host if request.client else "unknown"
    if not st.chat_limit.allow(ip):
        raise HTTPException(429, detail="Too many questions, try again later")
    question = body.question.strip()
    if not question:
        raise HTTPException(422, detail="question must not be empty")
    try:
        out = to_out(p, body.crop, await st.service.snapshot(p))
        answer = await st.llm.complete(SYSTEM, build_user_prompt(out.model_dump(include=CONTEXT_FIELDS), question))
    except UpstreamError as e:
        raise HTTPException(503, detail=f"Upstream unavailable: {str(e)[:200]}") from e
    return ChatOut(answer=answer, province_id=p.id, crop=body.crop, risk_level=out.level, confidence=out.confidence,
                   disclaimer="ការព្យាករណ៍ជាការប៉ាន់ស្មានតាមម៉ូដែល សូមស្តាប់ដំណឹងពីអាជ្ញាធរ។ / Model estimates only; follow local authorities.")
