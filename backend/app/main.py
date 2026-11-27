from contextlib import asynccontextmanager
import logging
import threading
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import auth as auth_router
from app.routers import ai_chat as ai_chat_router
from app.routers import sessions as sessions_router
from app.routers import proctoring as proctoring_router
from app.routers import portals as portals_router
from app.seed import seed_database

settings = get_settings()


_logger = logging.getLogger("aptivox.main")
_db_init_lock = threading.Lock()
_db_initialized = False
_db_init_error: str | None = None


def ensure_db_initialized() -> None:
    global _db_initialized, _db_init_error
    if _db_initialized:
        return
    with _db_init_lock:
        if _db_initialized:
            return
        try:
            Base.metadata.create_all(bind=engine)
            db = SessionLocal()
            try:
                seed_database(db)
            finally:
                db.close()
            _db_initialized = True
            _db_init_error = None
        except Exception as exc:
            _db_init_error = f"{type(exc).__name__}: {exc}"
            _logger.exception("Database initialization failed: %s", _db_init_error)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_db_initialized()
    yield


app = FastAPI(
    title="Aptivox API",
    version="0.1.0",
    description="AI-Assisted Coding Assessment Platform Backend",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.APP_URL, "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _init_db_on_first_request(request: Request, call_next):
    if request.url.path not in ("/health", "/api/config/public"):
        ensure_db_initialized()
        if not _db_initialized and _db_init_error:
            return JSONResponse(
                status_code=503,
                content={"detail": f"Database unavailable: {_db_init_error}"},
            )
    return await call_next(request)

app.include_router(auth_router.router)
app.include_router(sessions_router.router)
app.include_router(ai_chat_router.router)
app.include_router(proctoring_router.router)
app.include_router(portals_router.router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "db_initialized": _db_initialized,
        "db_error": _db_init_error,
    }


@app.get("/api/config/public")
def public_config():
    return settings.public_config()
