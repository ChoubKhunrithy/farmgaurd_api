"""Admin login for the web dashboard."""
from fastapi import APIRouter, Depends, HTTPException, Request

from src.config.settings import settings
from src.depends.security import create_access_token, credentials_valid, get_current_admin
from src.models.auth import LoginIn, TokenOut

router = APIRouter()


@router.post("/login", response_model=TokenOut)
async def login(request: Request, body: LoginIn) -> TokenOut:
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        raise HTTPException(503, detail="Admin login is not configured")
    ip = request.client.host if request.client else "unknown"
    if not request.app.state.login_limit.allow(ip):
        raise HTTPException(429, detail="Too many login attempts, try again later")
    if not credentials_valid(body.email, body.password):
        raise HTTPException(401, detail="Invalid email or password")
    return TokenOut(access_token=create_access_token(body.email.strip().lower()),
                    expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)


@router.get("/me")
async def me(admin: dict = Depends(get_current_admin)) -> dict:
    return {"email": admin["sub"], "role": admin["role"]}
