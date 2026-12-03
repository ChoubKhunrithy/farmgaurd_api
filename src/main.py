"""FarmGuard KH API.  Run: uvicorn src.main:app --reload"""
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from src.config.database import db
from src.config.settings import settings
from src.controllers import admin, auth, backtest, chat, reports, risk
from src.services.llm_service import LLM, AnthropicLLM
from src.services.openmeteo import OpenMeteoClient
from src.services.rate_limiter import RateLimiter
from src.services.risk_service import RiskService

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
logger = logging.getLogger("farmguard")


def _validate_env() -> None:
    """Fail fast on missing critical configuration."""
    if not settings.SECRET_KEY:
        raise RuntimeError("Missing SECRET_KEY (generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\")")
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        logger.warning("ADMIN_EMAIL/ADMIN_PASSWORD not set: admin login is disabled")
    if not settings.ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY not set: /api/v1/chat is disabled")


def create_app(transport: httpx.AsyncBaseTransport | None = None, llm: LLM | None = None,
               cache_ttl: float | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        _validate_env()
        try:
            await run_in_threadpool(db.ensure_indexes)
        except Exception:
            logger.warning("Failed to ensure indexes - database may be unavailable, continuing startup")
        headers = {"User-Agent": "FarmGuardKH/0.3 (student hackathon project)"}
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0), transport=transport, headers=headers) as client,                 httpx.AsyncClient(timeout=httpx.Timeout(30.0), transport=transport, headers=headers) as llm_client:
            app.state.service = RiskService(OpenMeteoClient(client), cache_ttl if cache_ttl is not None else settings.CACHE_TTL_SECONDS)
            app.state.report_limit = RateLimiter(10, 3600)
            app.state.chat_limit = RateLimiter(20, 3600)
            app.state.login_limit = RateLimiter(10, 900)
            app.state.llm = llm or (AnthropicLLM(llm_client, settings.ANTHROPIC_API_KEY, settings.CHAT_MODEL)
                                    if settings.ANTHROPIC_API_KEY else None)
            logger.info("Application started")
            yield

    app = FastAPI(title=settings.PROJECT_NAME, version=settings.VERSION, lifespan=lifespan, redirect_slashes=False)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins_list,
                       allow_methods=["GET", "POST", "PATCH"], allow_headers=["*"])

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(risk.router, prefix="/api/v1", tags=["risk"])
    app.include_router(backtest.router, prefix="/api/v1/backtest", tags=["backtest"])
    app.include_router(reports.router, prefix="/api/v1/reports", tags=["reports"])
    app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])
    app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
    app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])
    return app


app = create_app()
