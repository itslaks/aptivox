from datetime import datetime, timedelta, timezone
import difflib
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.auth import get_current_user
from app.config import get_settings
from app.database import get_db
from app.models import (
    AssessmentSession,
    Assignment,
    Challenge,
    CodeRevision,
    IntegrityLog,
    Profile,
    PromptTurn,
    Scorecard,
    TestRun,
)
from app.services.idempotency import (
    get_cached_idempotent_response,
    save_idempotent_response,
)
from app.services.sandbox import execute_tests
from app.services.scoring import evaluate_and_create_scorecard
from app.email_service import send_scorecard_email

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class StartSessionRequest(BaseModel):
    assignment_id: str | None = None
    challenge_id: str | None = None
    language: str = "python"


class RunTestsRequest(BaseModel):
    code: str | None = None
    language: str | None = None


class SaveDraftRequest(BaseModel):
    code: str
    language: str | None = None
    draft_chat: str | None = None
    split_ratio: float | None = None


def _compute_diff(old_code: str, new_code: str) -> str:
    return "\n".join(
        difflib.unified_diff(
            old_code.splitlines(),
            new_code.splitlines(),
            fromfile="prev",
            tofile="curr",
            lineterm="",
        )
    )


def _remaining_seconds(session: AssessmentSession) -> int:
    if not session.ends_at:
        return 0
    ends = session.ends_at
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=timezone.utc)
    return max(0, int((ends - datetime.now(timezone.utc)).total_seconds()))


def _assert_timer_active(db: Session, session: AssessmentSession) -> None:
    if session.status in ("active", "bug_injected") and session.ends_at and _remaining_seconds(session) <= 0:
        db.add(
            IntegrityLog(
                session_id=session.id,
                event_type="timer_expired",
                severity="info",
                details={"ends_at": session.ends_at.isoformat()},
                timestamp_offset_seconds=0.0,
            )
        )
        db.commit()
        raise HTTPException(
            status_code=408,
            detail={
                "code": "TIMER_EXPIRED",
                "message": "Time limit has expired. Submitting assessment.",
            },
        )


def _serialize_session(db: Session, session: AssessmentSession, challenge: Challenge) -> dict:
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
    runs = (
        db.query(TestRun)
        .filter(TestRun.session_id == session.id)
        .order_by(TestRun.created_at.desc())
        .all()
    )
    return {
        "id": session.id,
        "assignment_id": session.assignment_id,
        "candidate_id": session.candidate_id,
        "challenge_id": session.challenge_id,
        "language": session.language,
        "status": session.status,
        "started_at": session.started_at.isoformat() if session.started_at else None,
        "ends_at": session.ends_at.isoformat() if session.ends_at else None,
        "remaining_seconds": _remaining_seconds(session),
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "current_code": session.current_code,
        "context_summary": session.context_summary,
        "bug_injected": session.bug_injected,
        "bug_mutation_id": session.bug_mutation_id,
        "tokens_used": session.tokens_used,
        "debug_tokens_used": session.debug_tokens_used,
        "token_budget": challenge.token_budget,
        "prompt_count": session.prompt_count,
        "draft_state": session.draft_state or {},
        "challenge": {
            "id": challenge.id,
            "slug": challenge.slug,
            "title": challenge.title,
            "difficulty": challenge.difficulty,
            "statement": challenge.statement,
            "constraints": challenge.constraints,
            "sample_io": challenge.sample_io or [],
            "languages": challenge.languages or ["python"],
            "starter_code": challenge.starter_code or {},
            "public_tests": challenge.public_tests or [],
            "time_limit_minutes": challenge.time_limit_minutes,
            "token_budget": challenge.token_budget,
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
                "estimated_cost": t.estimated_cost,
                "context_before_tokens": t.context_before_tokens,
                "context_after_tokens": t.context_after_tokens,
                "is_debug_phase": t.is_debug_phase,
                "is_high_consumption": t.is_high_consumption,
                "consumption_reason": t.consumption_reason,
                "similarity_score": t.similarity_score,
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
        "test_runs": [
            {
                "id": tr.id,
                "phase": tr.phase,
                "passed_count": tr.passed_count,
                "total_count": tr.total_count,
                "results": tr.results,
                "created_at": tr.created_at.isoformat(),
            }
            for tr in runs
        ],
    }


@router.post("/start")
def start_or_resume_session(
    payload: StartSessionRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    assignment = None
    challenge_id = payload.challenge_id

    if payload.assignment_id:
        assignment = (
            db.query(Assignment)
            .filter(Assignment.id == payload.assignment_id, Assignment.candidate_id == user.id)
            .first()
        )
        if not assignment:
            raise HTTPException(status_code=404, detail="Assignment not found")
        challenge_id = assignment.challenge_id

        existing = (
            db.query(AssessmentSession)
            .filter(
                AssessmentSession.assignment_id == assignment.id,
                AssessmentSession.status != "completed",
            )
            .first()
        )
        if existing:
            chal = db.query(Challenge).filter(Challenge.id == existing.challenge_id).first()
            return _serialize_session(db, existing, chal)

    if not challenge_id:
        raise HTTPException(status_code=400, detail="assignment_id or challenge_id is required")

    challenge = db.query(Challenge).filter(Challenge.id == challenge_id).first()
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    lang = payload.language if payload.language in (challenge.languages or ["python"]) else (challenge.languages or ["python"])[0]
    starter = (challenge.starter_code or {}).get(lang, "")
    duration_min = challenge.time_limit_minutes or settings.DEFAULT_TIME_LIMIT_MINUTES

    session = AssessmentSession(
        assignment_id=assignment.id if assignment else None,
        candidate_id=user.id,
        challenge_id=challenge.id,
        language=lang,
        status="precheck",
        current_code=starter,
        ends_at=datetime.now(timezone.utc) + timedelta(minutes=duration_min),
    )
    db.add(session)
    db.flush()
    db.add(
        CodeRevision(
            session_id=session.id,
            revision_number=1,
            code=starter,
            diff_from_prev="",
            source="starter",
        )
    )
    if assignment:
        assignment.status = "in_progress"
    db.commit()
    db.refresh(session)
    return _serialize_session(db, session, challenge)


@router.get("/{session_id}")
def get_session(
    session_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.candidate_id != user.id and user.role not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Access denied")
    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    return _serialize_session(db, session, challenge)


@router.post("/{session_id}/activate")
def activate_session(
    session_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session or session.candidate_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    if session.status == "precheck":
        now = datetime.now(timezone.utc)
        duration_min = challenge.time_limit_minutes or settings.DEFAULT_TIME_LIMIT_MINUTES
        session.status = "active"
        session.started_at = now
        session.ends_at = now + timedelta(minutes=duration_min)
        db.add(
            IntegrityLog(
                session_id=session.id,
                event_type="session_started",
                severity="info",
                details={"fullscreen": True, "time_limit_minutes": duration_min},
                timestamp_offset_seconds=0.0,
            )
        )
        db.commit()
        db.refresh(session)
    return _serialize_session(db, session, challenge)


@router.post("/{session_id}/autosave")
def autosave_session(
    session_id: str,
    payload: SaveDraftRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session or session.candidate_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status == "completed":
        return {"saved": False, "reason": "completed"}

    if payload.language:
        session.language = payload.language
    if payload.code != session.current_code:
        rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
        diff = _compute_diff(session.current_code, payload.code)
        session.current_code = payload.code
        db.add(
            CodeRevision(
                session_id=session.id,
                revision_number=rev_count + 1,
                code=payload.code,
                diff_from_prev=diff,
                source="autosave",
            )
        )
    draft = dict(session.draft_state or {})
    if payload.draft_chat is not None:
        draft["draft_chat"] = payload.draft_chat
    if payload.split_ratio is not None:
        draft["split_ratio"] = payload.split_ratio
    session.draft_state = draft
    db.commit()
    return {"saved": True, "remaining_seconds": _remaining_seconds(session)}


def apply_bug_mutation(code: str, challenge: Challenge, language: str) -> tuple[str, str | None]:
    """
    Applies the first matching deterministic bug mutation from challenge.bug_mutations,
    with language-aware deterministic pattern fallbacks so any valid solution gets a
    reproducible bug injected.
    """
    for mut in challenge.bug_mutations or []:
        target_lang = mut.get("target_language", language)
        if target_lang == language and mut.get("find") and mut["find"] in code:
            mutated = code.replace(mut["find"], mut["replace"], 1)
            return mutated, mut.get("id")

    # Language-aware deterministic mutations for alternative valid implementations
    common_swaps = [
        ("[:k]", "[:k - 1]", "auto-slice-off-by-one"),
        (".most_common(k)", ".most_common(max(0, k - 1))", "auto-most-common-off-by-one"),
        (".slice(0, k)", ".slice(0, Math.max(0, k - 1))", "auto-js-slice-off-by-one"),
        ("<=", "<", "auto-lte-to-lt"),
        ("len(stack) == 0", "True", "auto-stack-empty-bypass"),
        ("stack.length === 0", "true", "auto-js-stack-empty-bypass"),
        ("last=False", "last=True", "auto-lru-eviction-order"),
        ("cache.keys().next().value", "[...cache.keys()].pop()", "auto-js-lru-eviction-order"),
        ("target - val", "val - target", "auto-complement-sign"),
        ("target - nums[i]", "nums[i] - target", "auto-js-complement-sign"),
    ]
    for find_pat, rep_pat, mut_id in common_swaps:
        if find_pat in code:
            return code.replace(find_pat, rep_pat, 1), mut_id

    lines = code.splitlines()
    for idx in range(len(lines) - 1, -1, -1):
        stripped = lines[idx].strip()
        if stripped.startswith("return "):
            indent = lines[idx][: len(lines[idx]) - len(lines[idx].lstrip())]
            if language == "python":
                lines[idx] = f"{indent}return None  # injected regression"
            else:
                lines[idx] = f"{indent}return null; // injected regression"
            return "\n".join(lines) + "\n", "auto-return-regression"
    return code, None


@router.post("/{session_id}/run-tests")
def run_public_tests(
    session_id: str,
    payload: RunTestsRequest,
    x_idempotency_key: str | None = Header(default=None),
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cached = get_cached_idempotent_response(db, x_idempotency_key, f"run_tests:{session_id}", user.id)
    if cached is not None:
        return cached

    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session or (session.candidate_id != user.id and user.role not in ("admin", "reviewer")):
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status == "completed":
        raise HTTPException(status_code=400, detail="Session already completed")
    _assert_timer_active(db, session)

    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    lang = payload.language or session.language
    code_to_run = payload.code if payload.code is not None else session.current_code

    if code_to_run != session.current_code:
        rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
        diff = _compute_diff(session.current_code, code_to_run)
        session.current_code = code_to_run
        db.add(
            CodeRevision(
                session_id=session.id,
                revision_number=rev_count + 1,
                code=code_to_run,
                diff_from_prev=diff,
                source="editor",
            )
        )

    exec_out = execute_tests(code_to_run, lang, challenge.public_tests or [])
    phase = "debug_public" if session.bug_injected else "public"
    run_row = TestRun(
        session_id=session.id,
        phase=phase,
        passed_count=exec_out["passed_count"],
        total_count=exec_out["total_count"],
        results=exec_out["results"],
        triggered_by="candidate",
    )
    db.add(run_row)

    # Update pass_rate_after on latest prompt turn
    latest_turn = (
        db.query(PromptTurn)
        .filter(PromptTurn.session_id == session.id)
        .order_by(PromptTurn.turn_index.desc())
        .first()
    )
    if latest_turn:
        latest_turn.pass_rate_after = exec_out["pass_rate"]

    offset = 0.0
    if session.started_at:
        sa = session.started_at
        if sa.tzinfo is None:
            sa = sa.replace(tzinfo=timezone.utc)
        offset = round((datetime.now(timezone.utc) - sa).total_seconds(), 2)

    db.add(
        IntegrityLog(
            session_id=session.id,
            event_type="tests_run",
            severity="info",
            details={
                "phase": phase,
                "passed_count": exec_out["passed_count"],
                "total_count": exec_out["total_count"],
            },
            timestamp_offset_seconds=offset,
        )
    )

    bug_just_injected = False
    bug_notice = None
    # Section 5 step 6: on first full public pass, apply predefined BUG MUTATION
    if (
        not session.bug_injected
        and exec_out["total_count"] > 0
        and exec_out["passed_count"] == exec_out["total_count"]
    ):
        session.pre_bug_code = code_to_run
        session.pre_bug_public_pass_at = datetime.now(timezone.utc)
        mutated_code, mut_id = apply_bug_mutation(code_to_run, challenge, lang)
        session.bug_injected = True
        session.bug_mutation_id = mut_id
        session.status = "bug_injected"
        session.current_code = mutated_code

        rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
        db.add(
            CodeRevision(
                session_id=session.id,
                revision_number=rev_count + 1,
                code=mutated_code,
                diff_from_prev=_compute_diff(code_to_run, mutated_code),
                source="bug_injection",
            )
        )
        db.add(
            IntegrityLog(
                session_id=session.id,
                event_type="bug_injected",
                severity="info",
                details={"mutation_id": mut_id},
                timestamp_offset_seconds=offset,
            )
        )
        # Re-run tests on the newly mutated code so tests now visibly fail
        exec_out = execute_tests(mutated_code, lang, challenge.public_tests or [])
        if exec_out["total_count"] > 0 and exec_out["passed_count"] == exec_out["total_count"]:
            # Ensure tests actually fail if candidate code resisted the first mutation
            lines = code_to_run.splitlines()
            for idx in range(len(lines) - 1, -1, -1):
                if lines[idx].strip().startswith("return "):
                    indent = lines[idx][: len(lines[idx]) - len(lines[idx].lstrip())]
                    lines[idx] = f"{indent}return None" if lang == "python" else f"{indent}return null;"
                    mutated_code = "\n".join(lines) + "\n"
                    session.current_code = mutated_code
                    exec_out = execute_tests(mutated_code, lang, challenge.public_tests or [])
                    break
        db.add(
            TestRun(
                session_id=session.id,
                phase="debug_public",
                passed_count=exec_out["passed_count"],
                total_count=exec_out["total_count"],
                results=exec_out["results"],
                triggered_by="bug_injection",
            )
        )
        bug_just_injected = True
        bug_notice = "A bug has been introduced. Find and fix it."

    db.commit()
    resp = {
        "phase": "debug_public" if session.bug_injected else "public",
        "passed_count": exec_out["passed_count"],
        "total_count": exec_out["total_count"],
        "pass_rate": exec_out["pass_rate"],
        "results": exec_out["results"],
        "bug_injected": session.bug_injected,
        "bug_just_injected": bug_just_injected,
        "bug_notice": bug_notice,
        "current_code": session.current_code,
    }
    save_idempotent_response(db, x_idempotency_key, f"run_tests:{session_id}", user.id, resp)
    return resp


def _serialize_candidate_report(
    session: AssessmentSession, challenge: Challenge, sc: Scorecard
) -> dict:
    # Proctoring summary is strictly omitted from candidate reports (Section 9)
    return {
        "session_id": session.id,
        "challenge_title": challenge.title,
        "difficulty": challenge.difficulty,
        "language": session.language,
        "tokens_used": session.tokens_used,
        "token_budget": challenge.token_budget,
        "prompt_count": session.prompt_count,
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "prompt_quality_score": sc.prompt_quality_score,
        "prompt_quality_reason": sc.prompt_quality_reason,
        "prompt_quality_breakdown": sc.prompt_quality_breakdown or [],
        "prompt_improvement_score": sc.prompt_improvement_score,
        "prompt_improvement_reason": sc.prompt_improvement_reason,
        "test_cases_score": sc.test_cases_score,
        "test_cases_reason": sc.test_cases_reason,
        "debug_score": sc.debug_score,
        "debug_reason": sc.debug_reason,
        "total_score": sc.total_score,
        "passed": sc.passed,
        "token_efficiency_rating": sc.token_efficiency_rating,
        "token_efficiency_analysis": sc.token_efficiency_analysis,
        "strengths": sc.strengths or [],
        "improvements": sc.improvements or [],
        "personalized_tips": sc.personalized_tips or [],
    }


@router.post("/{session_id}/submit")
async def submit_session(
    session_id: str,
    payload: RunTestsRequest | None = None,
    x_idempotency_key: str | None = Header(default=None),
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cached = get_cached_idempotent_response(db, x_idempotency_key, f"submit:{session_id}", user.id)
    if cached is not None:
        return cached

    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session or (session.candidate_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Session not found")

    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    candidate = db.query(Profile).filter(Profile.id == session.candidate_id).first()

    if payload and payload.code is not None and session.status != "completed":
        if payload.code != session.current_code:
            rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
            diff = _compute_diff(session.current_code, payload.code)
            session.current_code = payload.code
            db.add(
                CodeRevision(
                    session_id=session.id,
                    revision_number=rev_count + 1,
                    code=payload.code,
                    diff_from_prev=diff,
                    source="submission",
                )
            )
    if payload and payload.language:
        session.language = payload.language

    if session.status != "completed":
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        if session.assignment_id:
            assign = db.query(Assignment).filter(Assignment.id == session.assignment_id).first()
            if assign:
                assign.status = "completed"
        offset = 0.0
        if session.started_at:
            sa = session.started_at
            if sa.tzinfo is None:
                sa = sa.replace(tzinfo=timezone.utc)
            offset = round((datetime.now(timezone.utc) - sa).total_seconds(), 2)
        db.add(
            IntegrityLog(
                session_id=session.id,
                event_type="session_submitted",
                severity="info",
                details={"tokens_used": session.tokens_used},
                timestamp_offset_seconds=offset,
            )
        )
        db.commit()

    scorecard = await evaluate_and_create_scorecard(db, session, challenge, candidate)
    report = _serialize_candidate_report(session, challenge, scorecard)

    cand_name = f"{candidate.first_name} {candidate.last_name}".strip() or candidate.email
    send_scorecard_email(candidate.email, cand_name, challenge.title, report)

    save_idempotent_response(db, x_idempotency_key, f"submit:{session_id}", user.id, report)
    return report


@router.get("/{session_id}/report")
def get_candidate_report(
    session_id: str,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.candidate_id != user.id and user.role not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Access denied")
    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    scorecard = db.query(Scorecard).filter(Scorecard.session_id == session.id).first()
    if not scorecard:
        raise HTTPException(status_code=404, detail="Scorecard not generated yet")
    return _serialize_candidate_report(session, challenge, scorecard)
