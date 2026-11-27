from functools import lru_cache
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
_IS_VERCEL = bool(os.environ.get("VERCEL"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_PATH) if ROOT_ENV_PATH.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Supabase
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    DATABASE_URL: str = (
        os.environ.get("DATABASE_URL_POOLED")
        or os.environ.get("POSTGRES_URL")
        or ("sqlite:////tmp/skilltest_dev.db" if _IS_VERCEL else "sqlite:///./skilltest_dev.db")
    )

    # Admin bootstrap
    ADMIN_EMAIL: str = "pms.automated@gmail.com"

    # LLM
    LLM_PROVIDER: str = "gemini"
    CANDIDATE_AI_API_KEY: str = ""
    CANDIDATE_AI_MODEL: str = "gemini-2.5-flash"
    ADMIN_REVIEWER_AI_API_KEY: str = ""
    ADMIN_REVIEWER_AI_MODEL: str = "gemini-2.5-flash"
    JUDGE_MODEL: str = "gemini-2.5-flash"

    # Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SMTP_FROM: str = "noreply@example.com"
    DEV_OTP_BYPASS: bool = False

    # Sandbox
    SANDBOX_MODE: str = "subprocess"
    SANDBOX_IMAGE: str = "skilltest-sandbox:latest"
    SANDBOX_TIMEOUT_SECONDS: int = 5
    SANDBOX_MEMORY_MB: int = 256
    SANDBOX_CPU_LIMIT: float = 1.0
    PISTON_URL: str = "https://emkc.org/api/v2/piston/execute"
    JUDGE0_URL: str = ""
    JUDGE0_API_KEY: str = ""

    # Demo-tunable behavior
    AI_HOTKEY: str = "Ctrl+Shift+L"
    IDLE_PROMPT_SECONDS: int = 120
    GAZE_AWAY_SECONDS: int = 5
    PROCTOR_SENSITIVITY: str = "medium"
    PROCTOR_CONFIRM_FRAMES: int = 5
    CONTEXT_SUMMARIZE_AFTER_TURNS: int = 4
    TOKEN_AMBER_PERCENT: int = 70
    TOKEN_RED_PERCENT: int = 90
    HIGH_CONSUMPTION_MULTIPLIER: float = 2.0
    SIMILARITY_THRESHOLD: float = 0.85
    DEBUG_TOKEN_PENALTY_PERCENT: int = 30
    PASS_THRESHOLD: int = 60
    DEFAULT_TIME_LIMIT_MINUTES: int = 30

    # App URLs & security
    APP_URL: str = (
        f"https://{os.environ['VERCEL_URL']}" if os.environ.get("VERCEL_URL") else "http://localhost:3000"
    )
    BACKEND_URL: str = (
        f"https://{os.environ['VERCEL_URL']}" if os.environ.get("VERCEL_URL") else "http://localhost:8000"
    )
    JWT_SECRET: str = "change-this-dev-secret-in-production"
    STORAGE_LOCAL_DIR: str = "/tmp/storage_recordings" if _IS_VERCEL else "./storage_recordings"

    def public_config(self) -> dict:
        return {
            "ai_hotkey": self.AI_HOTKEY,
            "idle_prompt_seconds": self.IDLE_PROMPT_SECONDS,
            "gaze_away_seconds": self.GAZE_AWAY_SECONDS,
            "proctor_sensitivity": self.PROCTOR_SENSITIVITY,
            "proctor_confirm_frames": self.PROCTOR_CONFIRM_FRAMES,
            "context_summarize_after_turns": self.CONTEXT_SUMMARIZE_AFTER_TURNS,
            "token_amber_percent": self.TOKEN_AMBER_PERCENT,
            "token_red_percent": self.TOKEN_RED_PERCENT,
            "high_consumption_multiplier": self.HIGH_CONSUMPTION_MULTIPLIER,
            "similarity_threshold": self.SIMILARITY_THRESHOLD,
            "debug_token_penalty_percent": self.DEBUG_TOKEN_PENALTY_PERCENT,
            "pass_threshold": self.PASS_THRESHOLD,
            "default_time_limit_minutes": self.DEFAULT_TIME_LIMIT_MINUTES,
            "dev_otp_bypass": self.DEV_OTP_BYPASS,
            "supabase_configured": bool(self.SUPABASE_URL and self.SUPABASE_ANON_KEY),
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
