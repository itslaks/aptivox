from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import auth as auth_router
from app.routers import ai_chat as ai_chat_router
from app.routers import sessions as sessions_router
from app.routers import proctoring as proctoring_router
from app.routers import portals as portals_router
from app.seed import seed_database

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SkillTest API",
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

app.include_router(auth_router.router)
app.include_router(sessions_router.router)
app.include_router(ai_chat_router.router)
app.include_router(proctoring_router.router)
app.include_router(portals_router.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/config/public")
def public_config():
    return settings.public_config()
