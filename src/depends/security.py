"""Admin authentication (JWT). One admin account from env (ADMIN_EMAIL / ADMIN_PASSWORD)."""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from src.config.settings import settings

bearer_scheme = HTTPBearer(auto_error=False)


def credentials_valid(email: str, password: str) -> bool:
    """Constant-time check against the configured admin account. False if the admin is not configured."""
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        return False
    ok_email = secrets.compare_digest(email.strip().lower().encode(), settings.ADMIN_EMAIL.strip().lower().encode())
    ok_pwd = secrets.compare_digest(password.encode(), settings.ADMIN_PASSWORD.encode())
    return ok_email and ok_pwd


def create_access_token(subject: str, role: str = "admin") -> str:
    if not settings.SECRET_KEY:
        raise RuntimeError("SECRET_KEY is not set")
    now = datetime.now(timezone.utc)
    payload = {"sub": subject, "role": role, "iat": now, "jti": uuid.uuid4().hex,
               "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def verify_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError as e:
        raise HTTPException(401, detail="Invalid or expired token") from e


def get_current_admin(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    if credentials is None:
        raise HTTPException(401, detail="Not authenticated")
    payload = verify_access_token(credentials.credentials)
    if payload.get("role") != "admin":
        raise HTTPException(403, detail="Admin access required")
    return payload
