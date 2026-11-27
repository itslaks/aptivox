from datetime import datetime, timezone
from io import BytesIO
import secrets
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from app.auth import get_current_user, require_role
from app.config import get_settings
from app.database import get_db
from app.email_service import send_verification_email
from app.models import (
    AssessmentSession,
    Assignment,
    Challenge,
    CodeRevision,
    IntegrityLog,
    Profile,
    PromptTurn,
    Scorecard,
)
from app.routers.proctoring import PROCTOR_FLAG_EVENTS
from app.seed import RUBRIC_DEFINITION

router = APIRouter(tags=["portals"])


class UpdateSkillsRequest(BaseModel):
    skills: list[str]


class OverrideScoreRequest(BaseModel):
    component: str  # prompt_quality | prompt_improvement | test_cases | debug
    score: float
    reason: str


class CreateReviewerRequest(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr


class UpdateReviewerRequest(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    active: bool | None = None


class CreateChallengeRequest(BaseModel):
    title: str
    slug: str | None = None
    difficulty: str = "medium"
    statement: str
    constraints: str = ""
    sample_io: list[dict] = []
    languages: list[str] = ["python"]
    starter_code: dict = {}
    public_tests: list[dict] = []
    hidden_tests: list[dict] = []
    reference_solution: dict = {}
    bug_mutations: list[dict] = []
    time_limit_minutes: int = 30
    token_budget: int = 12000
    rubric_weights: dict | None = None


class BulkAssignRequest(BaseModel):
    challenge_id: str
    candidate_ids: list[str]
    due_date: str | None = None


def _effective_scores(sc: Scorecard) -> dict:
    ov = sc.overrides or {}
    pq = float(ov["prompt_quality"]["overridden"]) if "prompt_quality" in ov else sc.prompt_quality_score
    pi = float(ov["prompt_improvement"]["overridden"]) if "prompt_improvement" in ov else sc.prompt_improvement_score
    tc = float(ov["test_cases"]["overridden"]) if "test_cases" in ov else sc.test_cases_score
    db_s = float(ov["debug"]["overridden"]) if "debug" in ov else sc.debug_score
    total = round(pq + pi + tc + db_s, 1)
    return {
        "prompt_quality": pq,
        "prompt_improvement": pi,
        "test_cases": tc,
        "debug": db_s,
        "total": total,
    }


def _session_duration_minutes(s: AssessmentSession) -> float:
    if not s.started_at or not s.completed_at:
        return 0.0
    st = s.started_at if s.started_at.tzinfo else s.started_at.replace(tzinfo=timezone.utc)
    co = s.completed_at if s.completed_at.tzinfo else s.completed_at.replace(tzinfo=timezone.utc)
    return round(max(0.0, (co - st).total_seconds() / 60.0), 1)


@router.get("/api/candidate/dashboard")
def candidate_dashboard(
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assignments = (
        db.query(Assignment)
        .filter(Assignment.candidate_id == user.id)
        .order_by(Assignment.created_at.desc())
        .all()
    )
    sessions = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.candidate_id == user.id)
        .order_by(AssessmentSession.created_at.desc())
        .all()
    )
    scorecards = {
        sc.session_id: sc
        for sc in db.query(Scorecard)
        .filter(Scorecard.session_id.in_([s.id for s in sessions] or ["__none__"]))
        .all()
    }
    challenges = {c.id: c for c in db.query(Challenge).all()}

    assigned_list = []
    for a in assignments:
        c = challenges.get(a.challenge_id)
        if not c or a.status == "completed":
            continue
        assigned_list.append(
            {
                "assignment_id": a.id,
                "challenge_id": c.id,
                "title": c.title,
                "difficulty": c.difficulty,
                "due_date": a.due_date.isoformat() if a.due_date else None,
                "time_limit_minutes": c.time_limit_minutes,
                "token_budget": c.token_budget,
                "status": a.status,
            }
        )

    previous_tests = []
    aggregated_improvements: list[str] = []
    for s in sessions:
        if s.status != "completed":
            continue
        c = challenges.get(s.challenge_id)
        sc = scorecards.get(s.id)
        if not c or not sc:
            continue
        eff = _effective_scores(sc)
        previous_tests.append(
            {
                "session_id": s.id,
                "challenge_title": c.title,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
                "total_score": eff["total"],
                "passed": sc.passed,
                "tokens_used": s.tokens_used,
                "token_budget": c.token_budget,
                "token_efficiency_rating": sc.token_efficiency_rating,
            }
        )
        for imp in sc.improvements or []:
            if imp not in aggregated_improvements:
                aggregated_improvements.append(imp)

    return {
        "skills": user.skills or [],
        "assigned_tests": assigned_list,
        "previous_tests": previous_tests,
        "areas_of_improvement": aggregated_improvements[:6],
    }


@router.put("/api/candidate/skills")
def update_candidate_skills(
    payload: UpdateSkillsRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cleaned = [s.strip() for s in payload.skills if s.strip()]
    user.skills = cleaned
    db.commit()
    return {"skills": user.skills}


@router.get("/api/reviewer/sessions")
def list_reviewer_sessions(
    _user: Profile = Depends(require_role(["reviewer", "admin"])),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(AssessmentSession)
        .filter(AssessmentSession.status == "completed")
        .order_by(AssessmentSession.completed_at.desc())
        .all()
    )
    profiles = {p.id: p for p in db.query(Profile).all()}
    challenges = {c.id: c for c in db.query(Challenge).all()}
    scorecards = {sc.session_id: sc for sc in db.query(Scorecard).all()}

    rows = []
    for s in sessions:
        cand = profiles.get(s.candidate_id)
        chal = challenges.get(s.challenge_id)
        sc = scorecards.get(s.id)
        if not cand or not chal or not sc:
            continue

        turns = (
            db.query(PromptTurn)
            .filter(PromptTurn.session_id == s.id)
            .order_by(PromptTurn.turn_index.asc())
            .all()
        )
        proctor_flags = (
            db.query(IntegrityLog)
            .filter(
                IntegrityLog.session_id == s.id,
                IntegrityLog.event_type.in_(PROCTOR_FLAG_EVENTS),
            )
            .count()
        )
        eff = _effective_scores(sc)
        efficiency_pct = round(max(0.0, 100.0 - (s.tokens_used / max(1, chal.token_budget)) * 100.0), 1)
        rows.append(
            {
                "session_id": s.id,
                "candidate_id": cand.id,
                "candidate_name": f"{cand.first_name} {cand.last_name}".strip() or cand.email,
                "candidate_email": cand.email,
                "blurhash": cand.blurhash,
                "challenge_title": chal.title,
                "status": "Passed" if sc.passed else "Failed",
                "passed": sc.passed,
                "total_score": eff["total"],
                "prompt_quality": eff["prompt_quality"],
                "prompt_improvement": eff["prompt_improvement"],
                "test_cases": eff["test_cases"],
                "debug": eff["debug"],
                "tokens_used": s.tokens_used,
                "token_budget": chal.token_budget,
                "efficiency_percent": efficiency_pct,
                "token_sparkline": [t.total_tokens for t in turns],
                "proctor_flag_count": proctor_flags,
                "time_taken_minutes": _session_duration_minutes(s),
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            }
        )
    return {"sessions": rows}


@router.get("/api/reviewer/sessions/{session_id}")
def get_reviewer_session_detail(
    session_id: str,
    _user: Profile = Depends(require_role(["reviewer", "admin"])),
    db: Session = Depends(get_db),
):
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    cand = db.query(Profile).filter(Profile.id == session.candidate_id).first()
    chal = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    sc = db.query(Scorecard).filter(Scorecard.session_id == session.id).first()
    if not cand or not chal or not sc:
        raise HTTPException(status_code=404, detail="Session details incomplete")

    turns = (
        db.query(PromptTurn)
        .filter(PromptTurn.session_id == session.id)
        .order_by(PromptTurn.turn_index.asc())
        .all()
    )
    revisions = (
        db.query(CodeRevision)
        .filter(CodeRevision.session_id == session.id)
        .order_by(CodeRevision.revision_number.asc())
        .all()
    )
    logs = (
        db.query(IntegrityLog)
        .filter(IntegrityLog.session_id == session.id)
        .order_by(IntegrityLog.timestamp_offset_seconds.asc(), IntegrityLog.created_at.asc())
        .all()
    )
    eff = _effective_scores(sc)
    return {
        "session_id": session.id,
        "candidate": {
            "id": cand.id,
            "name": f"{cand.first_name} {cand.last_name}".strip() or cand.email,
            "email": cand.email,
            "blurhash": cand.blurhash,
        },
        "challenge": {
            "id": chal.id,
            "title": chal.title,
            "token_budget": chal.token_budget,
        },
        "language": session.language,
        "tokens_used": session.tokens_used,
        "debug_tokens_used": session.debug_tokens_used,
        "time_taken_minutes": _session_duration_minutes(session),
        "recording_chunks": session.recording_chunks or [],
        "scorecard": {
            "prompt_quality_score": eff["prompt_quality"],
            "prompt_quality_original": sc.prompt_quality_score,
            "prompt_quality_reason": sc.prompt_quality_reason,
            "prompt_quality_breakdown": sc.prompt_quality_breakdown or [],
            "prompt_improvement_score": eff["prompt_improvement"],
            "prompt_improvement_original": sc.prompt_improvement_score,
            "prompt_improvement_reason": sc.prompt_improvement_reason,
            "test_cases_score": eff["test_cases"],
            "test_cases_original": sc.test_cases_score,
            "test_cases_reason": sc.test_cases_reason,
            "debug_score": eff["debug"],
            "debug_original": sc.debug_score,
            "debug_reason": sc.debug_reason,
            "total_score": eff["total"],
            "passed": sc.passed,
            "token_efficiency_rating": sc.token_efficiency_rating,
            "token_efficiency_analysis": sc.token_efficiency_analysis,
            "overrides": sc.overrides or {},
        },
        "prompts": [
            {
                "id": t.id,
                "turn_index": t.turn_index,
                "user_prompt": t.user_prompt,
                "ai_response": t.ai_response,
                "prompt_tokens": t.prompt_tokens,
                "completion_tokens": t.completion_tokens,
                "total_tokens": t.total_tokens,
                "context_before_tokens": t.context_before_tokens,
                "context_after_tokens": t.context_after_tokens,
                "is_debug_phase": t.is_debug_phase,
                "is_high_consumption": t.is_high_consumption,
                "consumption_reason": t.consumption_reason,
                "pass_rate_after": t.pass_rate_after,
                "created_at": t.created_at.isoformat(),
            }
            for t in turns
        ],
        "revisions": [
            {
                "id": r.id,
                "revision_number": r.revision_number,
                "code": r.code,
                "diff_from_prev": r.diff_from_prev,
                "source": r.source,
                "created_at": r.created_at.isoformat(),
            }
            for r in revisions
        ],
        "integrity_logs": [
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


@router.post("/api/reviewer/sessions/{session_id}/override")
def override_score(
    session_id: str,
    payload: OverrideScoreRequest,
    user: Profile = Depends(require_role(["reviewer", "admin"])),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    limits = {
        "prompt_quality": (40.0, "prompt_quality_score"),
        "prompt_improvement": (10.0, "prompt_improvement_score"),
        "test_cases": (30.0, "test_cases_score"),
        "debug": (20.0, "debug_score"),
    }
    if payload.component not in limits:
        raise HTTPException(status_code=400, detail="Invalid score component")
    if not payload.reason.strip():
        raise HTTPException(status_code=400, detail="Override reason is mandatory")

    max_val, field_name = limits[payload.component]
    if payload.score < 0 or payload.score > max_val:
        raise HTTPException(status_code=400, detail=f"Score must be between 0 and {max_val}")

    sc = db.query(Scorecard).filter(Scorecard.session_id == session_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail="Scorecard not found")

    overrides = dict(sc.overrides or {})
    original_val = float(getattr(sc, field_name))
    overrides[payload.component] = {
        "original": original_val,
        "overridden": round(payload.score, 1),
        "reason": payload.reason.strip(),
        "reviewer_id": user.id,
        "reviewer_name": f"{user.first_name} {user.last_name}".strip() or user.email,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    sc.overrides = overrides
    eff = _effective_scores(sc)
    sc.total_score = eff["total"]
    sc.passed = eff["total"] >= settings.PASS_THRESHOLD
    db.commit()
    return {"overrides": sc.overrides, "total_score": sc.total_score, "passed": sc.passed}


@router.get("/api/reviewer/export.xlsx")
def export_reviewer_excel(
    _user: Profile = Depends(require_role(["reviewer", "admin"])),
    db: Session = Depends(get_db),
):
    data = list_reviewer_sessions(_user, db)["sessions"]
    wb = Workbook()
    ws = wb.active
    ws.title = "Assessment Results"
    headers = [
        "Candidate",
        "Prompt Quality",
        "Prompt Improvement",
        "Test Cases",
        "Debug",
        "Total",
        "Tokens Used",
        "Budget",
        "Efficiency Percent",
        "Time Taken",
    ]
    ws.append(headers)
    for row in data:
        ws.append(
            [
                row["candidate_name"],
                row["prompt_quality"],
                row["prompt_improvement"],
                row["test_cases"],
                row["debug"],
                row["total_score"],
                row["tokens_used"],
                row["token_budget"],
                row["efficiency_percent"],
                f"{row['time_taken_minutes']} min",
            ]
        )

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f"skilltest-results-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-Filename": filename,
            "Access-Control-Expose-Headers": "Content-Disposition, X-Export-Filename",
        },
    )


@router.get("/api/admin/overview")
def admin_overview(
    _user: Profile = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    reviewers = db.query(Profile).filter(Profile.role == "reviewer").all()
    candidates = db.query(Profile).filter(Profile.role == "candidate").all()
    challenges = db.query(Challenge).order_by(Challenge.created_at.desc()).all()
    assignments = db.query(Assignment).order_by(Assignment.created_at.desc()).all()

    return {
        "reviewers": [
            {
                "id": r.id,
                "email": r.email,
                "first_name": r.first_name,
                "last_name": r.last_name,
                "verified": r.verified,
                "active": r.active,
            }
            for r in reviewers
        ],
        "candidates": [
            {
                "id": c.id,
                "email": c.email,
                "first_name": c.first_name,
                "last_name": c.last_name,
                "skills": c.skills or [],
                "verified": c.verified,
            }
            for c in candidates
        ],
        "challenges": [
            {
                "id": ch.id,
                "slug": ch.slug,
                "title": ch.title,
                "difficulty": ch.difficulty,
                "languages": ch.languages or [],
                "time_limit_minutes": ch.time_limit_minutes,
                "token_budget": ch.token_budget,
                "public_test_count": len(ch.public_tests or []),
                "hidden_test_count": len(ch.hidden_tests or []),
            }
            for ch in challenges
        ],
        "assignments": [
            {
                "id": a.id,
                "challenge_id": a.challenge_id,
                "candidate_id": a.candidate_id,
                "status": a.status,
                "due_date": a.due_date.isoformat() if a.due_date else None,
            }
            for a in assignments
        ],
        "env_settings": {
            "LLM_PROVIDER": settings.LLM_PROVIDER,
            "CANDIDATE_AI_MODEL": settings.CANDIDATE_AI_MODEL,
            "ADMIN_REVIEWER_AI_MODEL": settings.ADMIN_REVIEWER_AI_MODEL,
            "JUDGE_MODEL": settings.JUDGE_MODEL,
            "SANDBOX_MODE": settings.SANDBOX_MODE,
            "DEV_OTP_BYPASS": settings.DEV_OTP_BYPASS,
            **settings.public_config(),
        },
    }


@router.post("/api/admin/reviewers")
def create_reviewer(
    payload: CreateReviewerRequest,
    _user: Profile = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    email = payload.email.strip().lower()
    if db.query(Profile).filter(Profile.email == email).first():
        raise HTTPException(status_code=409, detail="Email already exists")

    verify_token = secrets.token_urlsafe(32)
    reviewer = Profile(
        email=email,
        role="reviewer",
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        verified=False,
        onboarded=True,
        active=True,
        verify_token=verify_token,
    )
    db.add(reviewer)
    db.commit()
    db.refresh(reviewer)

    verify_url = f"{settings.APP_URL}/verify-email?token={verify_token}"
    send_verification_email(email, verify_url, "reviewer")
    if settings.DEV_OTP_BYPASS:
        print(f"[DEV_OTP_BYPASS] Reviewer verification link for {email}: {verify_url}", flush=True)

    return {
        "reviewer": {
            "id": reviewer.id,
            "email": reviewer.email,
            "first_name": reviewer.first_name,
            "last_name": reviewer.last_name,
            "verified": reviewer.verified,
            "active": reviewer.active,
        }
    }


@router.patch("/api/admin/reviewers/{reviewer_id}")
def update_reviewer(
    reviewer_id: str,
    payload: UpdateReviewerRequest,
    _user: Profile = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    rev = db.query(Profile).filter(Profile.id == reviewer_id, Profile.role == "reviewer").first()
    if not rev:
        raise HTTPException(status_code=404, detail="Reviewer not found")
    if payload.first_name is not None:
        rev.first_name = payload.first_name.strip()
    if payload.last_name is not None:
        rev.last_name = payload.last_name.strip()
    if payload.active is not None:
        rev.active = payload.active
    db.commit()
    return {
        "reviewer": {
            "id": rev.id,
            "email": rev.email,
            "first_name": rev.first_name,
            "last_name": rev.last_name,
            "verified": rev.verified,
            "active": rev.active,
        }
    }


@router.post("/api/admin/challenges")
def create_challenge(
    payload: CreateChallengeRequest,
    user: Profile = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    slug = (payload.slug or payload.title.lower().replace(" ", "-")).strip()
    if db.query(Challenge).filter(Challenge.slug == slug).first():
        slug = f"{slug}-{secrets.token_hex(2)}"

    chal = Challenge(
        slug=slug,
        title=payload.title.strip(),
        difficulty=payload.difficulty,
        statement=payload.statement,
        constraints=payload.constraints,
        sample_io=payload.sample_io,
        languages=payload.languages,
        starter_code=payload.starter_code
        or {lang: "def solve(*args):\n    pass\n" if lang == "python" else "function solve() {}\n" for lang in payload.languages},
        public_tests=payload.public_tests,
        hidden_tests=payload.hidden_tests,
        reference_solution=payload.reference_solution,
        bug_mutations=payload.bug_mutations,
        time_limit_minutes=payload.time_limit_minutes,
        token_budget=payload.token_budget,
        rubric_weights=payload.rubric_weights or RUBRIC_DEFINITION,
        created_by=user.id,
    )
    db.add(chal)
    db.commit()
    db.refresh(chal)
    return {"challenge": {"id": chal.id, "slug": chal.slug, "title": chal.title}}


@router.post("/api/admin/assignments")
def create_assignments(
    payload: BulkAssignRequest,
    user: Profile = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    chal = db.query(Challenge).filter(Challenge.id == payload.challenge_id).first()
    if not chal:
        raise HTTPException(status_code=404, detail="Challenge not found")

    due = None
    if payload.due_date:
        try:
            due = datetime.fromisoformat(payload.due_date.replace("Z", "+00:00"))
        except ValueError:
            due = None

    created = []
    for cid in payload.candidate_ids:
        cand = db.query(Profile).filter(Profile.id == cid, Profile.role == "candidate").first()
        if not cand:
            continue
        asgn = Assignment(
            challenge_id=chal.id,
            candidate_id=cand.id,
            assigned_by=user.id,
            due_date=due,
            status="assigned",
        )
        db.add(asgn)
        created.append(asgn)
    db.commit()
    return {"assigned_count": len(created)}
