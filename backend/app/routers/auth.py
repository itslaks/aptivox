from datetime import datetime, timedelta, timezone
import logging
import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
import httpx
from app.auth import create_access_token, get_current_user
from app.config import get_settings
from app.database import get_db
from app.email_service import send_otp_email, send_verification_email
from app.models import OtpCode, Profile

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger("skilltest.auth")


class RegisterRequest(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str


class SendOtpRequest(BaseModel):
    email: EmailStr


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    code: str


class OnboardingRequest(BaseModel):
    skills: list[str]


def _serialize_profile(p: Profile) -> dict:
    return {
        "id": p.id,
        "email": p.email,
        "role": p.role,
        "first_name": p.first_name,
        "last_name": p.last_name,
        "phone": p.phone,
        "skills": p.skills or [],
        "onboarded": p.onboarded,
        "verified": p.verified,
        "active": p.active,
        "blurhash": p.blurhash,
    }


@router.post("/register")
def register_candidate(payload: RegisterRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.strip().lower()
    existing = db.query(Profile).filter(Profile.email == email).first()
    if existing:
        if not existing.verified:
            verify_token = secrets.token_urlsafe(32)
            existing.first_name = payload.first_name.strip()
            existing.last_name = payload.last_name.strip()
            existing.phone = payload.phone.strip()
            existing.verify_token = verify_token
            db.commit()
            verify_url = f"{settings.APP_URL}/verify-email?token={verify_token}"
            send_verification_email(email, verify_url, existing.role)
            return {
                "message": "Verification email re-sent. Check your inbox to confirm your address before signing in.",
                "email": email,
            }
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Please sign in.",
        )

    verify_token = secrets.token_urlsafe(32)
    profile = Profile(
        email=email,
        role="candidate",
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        phone=payload.phone.strip(),
        skills=[],
        onboarded=False,
        verified=False,
        active=True,
        verify_token=verify_token,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)

    verify_url = f"{settings.APP_URL}/verify-email?token={verify_token}"

    # If Supabase is configured, also register/invite via Supabase Auth admin API
    if settings.SUPABASE_URL and settings.SUPABASE_SERVICE_ROLE_KEY:
        try:
            httpx.post(
                f"{settings.SUPABASE_URL}/auth/v1/admin/users",
                headers={
                    "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
                    "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
                },
                json={
                    "email": email,
                    "email_confirm": False,
                    "user_metadata": {
                        "role": "candidate",
                        "first_name": profile.first_name,
                        "last_name": profile.last_name,
                    },
                },
                timeout=8.0,
            )
        except Exception as exc:
            logger.warning("Supabase user sync warning: %s", exc)

    send_verification_email(email, verify_url, "candidate")
    if settings.DEV_OTP_BYPASS:
        logger.warning("[DEV_OTP_BYPASS] Verification link for %s: %s", email, verify_url)
        print(f"[DEV_OTP_BYPASS] Verification link for {email}: {verify_url}", flush=True)

    return {
        "message": "Check your email to confirm your address before signing in.",
        "email": email,
    }


@router.get("/confirm-email")
@router.get("/verify-email")
def confirm_email(token: str, db: Session = Depends(get_db)):
    profile = db.query(Profile).filter(Profile.verify_token == token).first()
    if not profile:
        raise HTTPException(status_code=400, detail="Invalid or expired verification link.")

    profile.verified = True
    profile.verify_token = None
    db.commit()
    return {
        "confirmed": True,
        "message": "Your email address has been verified successfully!",
        "email": profile.email,
        "role": profile.role,
    }


@router.post("/send-otp")
def send_otp(payload: SendOtpRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.strip().lower()
    profile = db.query(Profile).filter(Profile.email == email).first()

    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "UNREGISTERED",
                "message": "No account found for this email. Create a candidate account first.",
            },
        )
    if not profile.verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "UNVERIFIED",
                "message": "Email not verified yet. Open the confirmation link sent to your inbox.",
            },
        )
    if not profile.active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "INACTIVE",
                "message": "This account has been deactivated by an administrator.",
            },
        )

    code = f"{secrets.randbelow(1000000):06d}"
    otp_record = OtpCode(
        email=email,
        code=code,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        used=False,
    )
    db.add(otp_record)
    db.commit()

    # If Supabase Auth OTP is configured, trigger Supabase OTP email
    if settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and not settings.DEV_OTP_BYPASS:
        try:
            httpx.post(
                f"{settings.SUPABASE_URL}/auth/v1/otp",
                headers={"apikey": settings.SUPABASE_ANON_KEY},
                json={"email": email, "create_user": False},
                timeout=8.0,
            )
        except Exception as exc:
            logger.warning("Supabase OTP warning: %s", exc)

    send_otp_email(email, code)
    if settings.DEV_OTP_BYPASS:
        logger.warning("[DEV_OTP_BYPASS] Login OTP for %s: %s", email, code)
        print(f"[DEV_OTP_BYPASS] Login OTP for {email}: {code}", flush=True)

    return {"sent": True, "email": email, "cooldown_seconds": 30}


@router.post("/verify-otp")
def verify_otp(payload: VerifyOtpRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.strip().lower()
    code = payload.code.strip()

    profile = db.query(Profile).filter(Profile.email == email).first()
    if not profile or not profile.verified or not profile.active:
        raise HTTPException(status_code=403, detail="Account is not eligible to sign in.")

    # Verify against Supabase if configured and DEV_OTP_BYPASS is false
    verified_via_supabase = False
    if settings.SUPABASE_URL and settings.SUPABASE_ANON_KEY and not settings.DEV_OTP_BYPASS:
        try:
            resp = httpx.post(
                f"{settings.SUPABASE_URL}/auth/v1/verify",
                headers={"apikey": settings.SUPABASE_ANON_KEY},
                json={"email": email, "token": code, "type": "email"},
                timeout=8.0,
            )
            if resp.status_code == 200:
                verified_via_supabase = True
        except Exception as exc:
            logger.warning("Supabase verify fallback: %s", exc)

    if not verified_via_supabase:
        now = datetime.now(timezone.utc)
        otp = (
            db.query(OtpCode)
            .filter(OtpCode.email == email, OtpCode.code == code, OtpCode.used.is_(False))
            .order_by(OtpCode.created_at.desc())
            .first()
        )
        if not otp:
            raise HTTPException(status_code=400, detail="Invalid verification code.")
        exp = otp.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=400, detail="Verification code has expired.")
        otp.used = True
        db.commit()

    token = create_access_token(profile)
    return {
        "access_token": token,
        "user": _serialize_profile(profile),
    }


@router.post("/onboarding")
def complete_onboarding(
    payload: OnboardingRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cleaned = [s.strip() for s in payload.skills if s.strip()]
    if not cleaned:
        raise HTTPException(status_code=400, detail="Select at least one skill to continue.")
    user.skills = cleaned
    user.onboarded = True
    db.commit()
    db.refresh(user)
    return {"user": _serialize_profile(user)}


@router.get("/me")
def get_me(user: Profile = Depends(get_current_user)):
    return {"user": _serialize_profile(user)}
