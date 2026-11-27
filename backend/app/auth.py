from datetime import datetime, timedelta, timezone
from typing import Iterable
import jwt
from fastapi import Depends, HTTPException, Header, status
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.models import Profile


def create_access_token(profile: Profile) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": profile.id,
        "email": profile.email,
        "role": profile.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=12)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    settings = get_settings()
    # Try backend JWT secret first, then Supabase JWT if configured
    for secret in [settings.JWT_SECRET, settings.SUPABASE_SERVICE_ROLE_KEY]:
        if not secret:
            continue
        try:
            return jwt.decode(
                token,
                secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
        except jwt.PyJWTError:
            continue
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
    )


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Profile:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_token(token)
    user_id = payload.get("sub")
    email = payload.get("email")

    profile = None
    if user_id:
        profile = db.query(Profile).filter(Profile.id == user_id).first()
    if not profile and email:
        profile = db.query(Profile).filter(Profile.email == email.lower()).first()

    if not profile or not profile.active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found or deactivated",
        )
    return profile


def require_role(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _dependency(user: Profile = Depends(get_current_user)) -> Profile:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return user

    return _dependency
