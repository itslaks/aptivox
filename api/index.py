import sys
from pathlib import Path

# Ensure backend/ is importable when running as a Vercel serverless function
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from app.main import app  # noqa: E402
except Exception as exc:  # pragma: no cover
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse

    _err = f"{type(exc).__name__}: {exc}"
    app = FastAPI()

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
    async def _import_error(path: str = ""):
        return JSONResponse(status_code=500, content={"status": "import_error", "detail": _err})
