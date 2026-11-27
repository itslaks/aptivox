from datetime import datetime, timezone
from pathlib import Path
import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.auth import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models import AssessmentSession, IntegrityLog, Profile

router = APIRouter(prefix="/api/sessions", tags=["proctoring"])

PROCTOR_FLAG_EVENTS = {
    "other_person",
    "electronic_device",
    "tab_switch",
    "window_blur",
    "fullscreen_exit",
    "gaze_away",
    "face_not_visible",
    "device_disconnected",
    "paste_detected",
}

FRIENDLY_WARNINGS = {
    "other_person": "Another person was detected in your camera frame. Please ensure you are alone.",
    "electronic_device": "An external electronic device was detected in frame. Please keep phones and secondary screens away.",
    "tab_switch": "Tab switch detected. Please remain on the assessment tab.",
    "window_blur": "Window focus left the assessment screen.",
    "fullscreen_exit": "You exited fullscreen mode. Please re-enter fullscreen.",
    "gaze_away": "Your gaze moved away from the screen for an extended period.",
    "face_not_visible": "Your face is not clearly visible to the camera.",
    "device_disconnected": "Camera or microphone signal was interrupted.",
    "paste_detected": "Large paste event logged in the session integrity record.",
}


class ProctorEventRequest(BaseModel):
    event_type: str
    details: dict = {}
    snapshot_data: str | None = None
    timestamp_offset_seconds: float | None = None


@router.post("/{session_id}/proctor-events")
def log_proctor_event(
    session_id: str,
    payload: ProctorEventRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session or (session.candidate_id != user.id and user.role not in ("admin", "reviewer")):
        raise HTTPException(status_code=404, detail="Session not found")

    prior_count = (
        db.query(IntegrityLog)
        .filter(
            IntegrityLog.session_id == session.id,
            IntegrityLog.event_type == payload.event_type,
        )
        .count()
    )
    occurrence = prior_count + 1

    if payload.event_type not in PROCTOR_FLAG_EVENTS:
        severity = "info"
        warning = None
    else:
        if occurrence == 1:
            severity = "low"
        elif occurrence <= 3:
            severity = "medium"
        else:
            severity = "high"
        warning = FRIENDLY_WARNINGS.get(payload.event_type) if occurrence == 1 else None

    offset = payload.timestamp_offset_seconds
    if offset is None:
        if session.started_at:
            sa = session.started_at
            if sa.tzinfo is None:
                sa = sa.replace(tzinfo=timezone.utc)
            offset = round((datetime.now(timezone.utc) - sa).total_seconds(), 2)
        else:
            offset = 0.0

    # Store only a compact evidence snapshot (capped at 120KB)
    snap = payload.snapshot_data[:120_000] if payload.snapshot_data else None
    entry = IntegrityLog(
        session_id=session.id,
        event_type=payload.event_type,
        severity=severity,
        details={**payload.details, "occurrence": occurrence},
        snapshot_data=snap,
        timestamp_offset_seconds=offset,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)

    return {
        "logged": True,
        "id": entry.id,
        "event_type": entry.event_type,
        "severity": severity,
        "occurrence": occurrence,
        "inline_warning": warning,
        "timestamp_offset_seconds": offset,
    }


@router.post("/{session_id}/recording-chunk")
async def upload_recording_chunk(
    session_id: str,
    chunk_index: int = Form(default=0),
    chunk: UploadFile = File(...),
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session or (session.candidate_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Session not found")

    raw = await chunk.read()
    filename = f"chunk-{chunk_index:04d}.webm"
    storage_path = f"{session.id}/{filename}"

    uploaded_to_supabase = False
    if settings.SUPABASE_URL and settings.SUPABASE_SERVICE_ROLE_KEY:
        try:
            url = f"{settings.SUPABASE_URL}/storage/v1/object/recordings/{storage_path}"
            resp = httpx.post(
                url,
                headers={
                    "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
                    "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
                    "Content-Type": chunk.content_type or "video/webm",
                    "x-upsert": "true",
                },
                content=raw,
                timeout=15.0,
            )
            if resp.status_code in (200, 201):
                uploaded_to_supabase = True
        except Exception:
            pass

    if not uploaded_to_supabase:
        base_dir = Path(settings.STORAGE_LOCAL_DIR) / session.id
        base_dir.mkdir(parents=True, exist_ok=True)
        (base_dir / filename).write_bytes(raw)

    chunks = list(session.recording_chunks or [])
    if filename not in chunks:
        chunks.append(filename)
        session.recording_chunks = chunks
        db.commit()

    return {"uploaded": True, "filename": filename, "supabase": uploaded_to_supabase}


@router.get("/{session_id}/recording/{filename}")
def get_recording_chunk(
    session_id: str,
    filename: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.candidate_id != user.id and user.role not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Access denied")

    safe_name = Path(filename).name
    local_path = Path(settings.STORAGE_LOCAL_DIR) / session.id / safe_name
    if local_path.exists():
        return FileResponse(local_path, media_type="video/webm")

    if settings.SUPABASE_URL and settings.SUPABASE_SERVICE_ROLE_KEY:
        url = f"{settings.SUPABASE_URL}/storage/v1/object/recordings/{session.id}/{safe_name}"
        resp = httpx.get(
            url,
            headers={
                "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
                "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
            },
            timeout=15.0,
        )
        if resp.status_code == 200:
            return Response(content=resp.content, media_type="video/webm")

    raise HTTPException(status_code=404, detail="Recording chunk not found")


@router.get("/{session_id}/integrity-logs")
def list_integrity_logs(
    session_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Reviewer or Admin role required")
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    logs = (
        db.query(IntegrityLog)
        .filter(IntegrityLog.session_id == session_id)
        .order_by(IntegrityLog.timestamp_offset_seconds.asc(), IntegrityLog.created_at.asc())
        .all()
    )
    return {
        "recording_chunks": session.recording_chunks or [],
        "events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "severity": e.severity,
                "details": e.details,
                "snapshot_data": e.snapshot_data,
                "timestamp_offset_seconds": e.timestamp_offset_seconds,
                "created_at": e.created_at.isoformat(),
            }
            for e in logs
        ],
    }
