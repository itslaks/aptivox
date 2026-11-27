import difflib
import json
import re
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.auth import get_current_user
from app.config import get_settings
from app.database import SessionLocal, get_db
from app.models import (
    AssessmentSession,
    Assignment,
    Challenge,
    CodeRevision,
    IntegrityLog,
    Profile,
    PromptTurn,
)
from app.services.idempotency import (
    get_cached_idempotent_response,
    save_idempotent_response,
)
from app.services.llm_provider import get_llm_provider
from app.services.token_engine import (
    analyze_prompt_efficiency,
    build_optimized_context,
    build_system_instruction,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class EstimateRequest(BaseModel):
    prompt: str


class PromptRequest(BaseModel):
    prompt: str
    code: str | None = None
    language: str | None = None


def _extract_code_block(text: str) -> str | None:
    match = re.search(r"```(?:python|javascript|js|py)?\s*\n([\s\S]*?)```", text)
    if match:
        return match.group(1).strip() + "\n"
    return None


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


def _get_owned_session(db: Session, session_id: str, user: Profile) -> AssessmentSession:
    session = db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.candidate_id != user.id and user.role not in ("admin", "reviewer"):
        raise HTTPException(status_code=403, detail="Access denied for this session")
    return session


@router.post("/{session_id}/estimate-tokens")
def estimate_prompt_tokens(
    session_id: str,
    payload: EstimateRequest,
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _get_owned_session(db, session_id, user)
    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    analysis = analyze_prompt_efficiency(db, session, challenge, payload.prompt)
    projected_total = session.tokens_used + analysis["estimated_turn_tokens"]
    budget = challenge.token_budget
    pct = round((projected_total / max(1, budget)) * 100, 1)

    return {
        **analysis,
        "tokens_used": session.tokens_used,
        "token_budget": budget,
        "projected_total_tokens": projected_total,
        "projected_percent": pct,
        "budget_exhausted": session.tokens_used >= budget,
    }


@router.post("/{session_id}/prompt")
async def send_prompt(
    session_id: str,
    payload: PromptRequest,
    x_idempotency_key: str | None = Header(default=None),
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cached = get_cached_idempotent_response(db, x_idempotency_key, f"prompt:{session_id}", user.id)
    if cached is not None:
        return cached

    session = _get_owned_session(db, session_id, user)
    if session.status == "completed":
        raise HTTPException(status_code=400, detail="Session is already completed.")
    if session.ends_at:
        ends = session.ends_at if session.ends_at.tzinfo else session.ends_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > ends:
            raise HTTPException(
                status_code=408,
                detail={"code": "TIMER_EXPIRED", "message": "Time limit has expired. Please submit."},
            )

    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    if session.tokens_used >= challenge.token_budget:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "BUDGET_EXHAUSTED",
                "message": "Token budget exhausted. AI chat is locked; editor and test runner stay usable.",
            },
        )

    if payload.language and payload.language in (challenge.languages or ["python"]):
        session.language = payload.language
    if payload.code is not None and payload.code != session.current_code:
        rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
        diff = _compute_diff(session.current_code, payload.code)
        session.current_code = payload.code
        db.add(
            CodeRevision(
                session_id=session.id,
                revision_number=rev_count + 1,
                code=payload.code,
                diff_from_prev=diff,
                source="editor",
            )
        )
        db.flush()

    opt = await build_optimized_context(db, session, challenge, payload.prompt)
    provider, model, api_key = get_llm_provider("candidate")
    llm_res = await provider.generate(
        messages=opt.messages,
        system_instruction=opt.system_instruction,
        model=model,
        api_key=api_key,
        max_tokens=1024,
    )

    efficiency = analyze_prompt_efficiency(
        db, session, challenge, payload.prompt, projected_turn_tokens=llm_res.total_tokens
    )

    turn_index = session.prompt_count + 1
    turn = PromptTurn(
        session_id=session.id,
        turn_index=turn_index,
        user_prompt=payload.prompt,
        ai_response=llm_res.text,
        prompt_tokens=llm_res.prompt_tokens,
        completion_tokens=llm_res.completion_tokens,
        total_tokens=llm_res.total_tokens,
        estimated_cost=llm_res.estimated_cost,
        context_before_tokens=opt.context_before_tokens,
        context_after_tokens=opt.context_after_tokens,
        is_debug_phase=session.bug_injected,
        is_high_consumption=efficiency["is_high_consumption"],
        consumption_reason=efficiency["consumption_reason"],
        similarity_score=efficiency["max_similarity"],
    )
    db.add(turn)

    session.prompt_count = turn_index
    session.tokens_used += llm_res.total_tokens
    if session.bug_injected:
        session.debug_tokens_used += llm_res.total_tokens

    extracted_code = _extract_code_block(llm_res.text)
    if extracted_code and not session.bug_injected:
        rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
        diff = _compute_diff(session.current_code, extracted_code)
        session.current_code = extracted_code
        db.add(
            CodeRevision(
                session_id=session.id,
                revision_number=rev_count + 1,
                code=extracted_code,
                diff_from_prev=diff,
                source="ai",
            )
        )

    offset = 0.0
    if session.started_at:
        sa = session.started_at
        if sa.tzinfo is None:
            sa = sa.replace(tzinfo=timezone.utc)
        offset = round((datetime.now(timezone.utc) - sa).total_seconds(), 2)

    db.add(
        IntegrityLog(
            session_id=session.id,
            event_type="ai_prompt_sent",
            severity="info",
            details={
                "turn_index": turn_index,
                "total_tokens": llm_res.total_tokens,
                "context_before_tokens": opt.context_before_tokens,
                "context_after_tokens": opt.context_after_tokens,
                "is_high_consumption": efficiency["is_high_consumption"],
            },
            timestamp_offset_seconds=offset,
        )
    )
    db.commit()
    db.refresh(turn)
    db.refresh(session)

    response_payload = {
        "turn": {
            "id": turn.id,
            "turn_index": turn.turn_index,
            "user_prompt": turn.user_prompt,
            "ai_response": turn.ai_response,
            "prompt_tokens": turn.prompt_tokens,
            "completion_tokens": turn.completion_tokens,
            "total_tokens": turn.total_tokens,
            "estimated_cost": turn.estimated_cost,
            "context_before_tokens": turn.context_before_tokens,
            "context_after_tokens": turn.context_after_tokens,
            "is_debug_phase": turn.is_debug_phase,
            "is_high_consumption": turn.is_high_consumption,
            "consumption_reason": turn.consumption_reason,
            "similarity_score": turn.similarity_score,
        },
        "tokens_used": session.tokens_used,
        "token_budget": challenge.token_budget,
        "debug_tokens_used": session.debug_tokens_used,
        "budget_exhausted": session.tokens_used >= challenge.token_budget,
        "extracted_code": extracted_code,
        "current_code": session.current_code,
        "hints": efficiency["hints"],
        "context_summarized": opt.summarized,
    }
    save_idempotent_response(db, x_idempotency_key, f"prompt:{session_id}", user.id, response_payload)
    return response_payload


@router.post("/{session_id}/prompt/stream")
async def stream_prompt(
    session_id: str,
    payload: PromptRequest,
    x_idempotency_key: str | None = Header(default=None),
    user: Profile = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cached = get_cached_idempotent_response(db, x_idempotency_key, f"prompt_stream:{session_id}", user.id)
    if cached is not None:
        async def _replay():
            yield f"data: {json.dumps({'type': 'delta', 'text': cached['turn']['ai_response']})}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'payload': cached})}\n\n"
        return StreamingResponse(_replay(), media_type="text/event-stream")

    session = _get_owned_session(db, session_id, user)
    if session.status == "completed":
        raise HTTPException(status_code=400, detail="Session is already completed.")
    if session.ends_at:
        ends = session.ends_at if session.ends_at.tzinfo else session.ends_at.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) > ends:
            raise HTTPException(
                status_code=408,
                detail={"code": "TIMER_EXPIRED", "message": "Time limit has expired. Please submit."},
            )

    challenge = db.query(Challenge).filter(Challenge.id == session.challenge_id).first()
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    if session.tokens_used >= challenge.token_budget:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "BUDGET_EXHAUSTED",
                "message": "Token budget exhausted. AI chat is locked; editor and test runner stay usable.",
            },
        )

    if payload.language and payload.language in (challenge.languages or ["python"]):
        session.language = payload.language
    if payload.code is not None and payload.code != session.current_code:
        rev_count = db.query(CodeRevision).filter(CodeRevision.session_id == session.id).count()
        diff = _compute_diff(session.current_code, payload.code)
        session.current_code = payload.code
        db.add(
            CodeRevision(
                session_id=session.id,
                revision_number=rev_count + 1,
                code=payload.code,
                diff_from_prev=diff,
                source="editor",
            )
        )
        db.flush()

    opt = await build_optimized_context(db, session, challenge, payload.prompt)
    provider, model, api_key = get_llm_provider("candidate")
    user_id = user.id
    challenge_id = challenge.id
    challenge_budget = challenge.token_budget
    # Capture optimized context values and close request-bound ORM references cleanly
    opt_messages = opt.messages
    opt_system = opt.system_instruction
    opt_before = opt.context_before_tokens
    opt_after = opt.context_after_tokens
    opt_summarized = opt.summarized
    db.commit()

    async def event_stream():
        final_result = None
        async for evt in provider.stream(
            messages=opt_messages,
            system_instruction=opt_system,
            model=model,
            api_key=api_key,
            max_tokens=1024,
        ):
            if evt["type"] == "delta":
                yield f"data: {json.dumps({'type': 'delta', 'text': evt['text']})}\n\n"
            elif evt["type"] == "done":
                final_result = evt["result"]

        if final_result is None:
            return

        stream_db = SessionLocal()
        try:
            s_session = stream_db.query(AssessmentSession).filter(AssessmentSession.id == session_id).first()
            s_challenge = stream_db.query(Challenge).filter(Challenge.id == challenge_id).first()
            if not s_session or not s_challenge:
                return

            efficiency = analyze_prompt_efficiency(
                stream_db, s_session, s_challenge, payload.prompt, projected_turn_tokens=final_result.total_tokens
            )
            turn_index = s_session.prompt_count + 1
            turn = PromptTurn(
                session_id=s_session.id,
                turn_index=turn_index,
                user_prompt=payload.prompt,
                ai_response=final_result.text,
                prompt_tokens=final_result.prompt_tokens,
                completion_tokens=final_result.completion_tokens,
                total_tokens=final_result.total_tokens,
                estimated_cost=final_result.estimated_cost,
                context_before_tokens=opt_before,
                context_after_tokens=opt_after,
                is_debug_phase=s_session.bug_injected,
                is_high_consumption=efficiency["is_high_consumption"],
                consumption_reason=efficiency["consumption_reason"],
                similarity_score=efficiency["max_similarity"],
            )
            stream_db.add(turn)

            s_session.prompt_count = turn_index
            s_session.tokens_used += final_result.total_tokens
            if s_session.bug_injected:
                s_session.debug_tokens_used += final_result.total_tokens

            extracted_code = _extract_code_block(final_result.text)
            if extracted_code and not s_session.bug_injected:
                rev_count = stream_db.query(CodeRevision).filter(CodeRevision.session_id == s_session.id).count()
                diff = _compute_diff(s_session.current_code, extracted_code)
                s_session.current_code = extracted_code
                stream_db.add(
                    CodeRevision(
                        session_id=s_session.id,
                        revision_number=rev_count + 1,
                        code=extracted_code,
                        diff_from_prev=diff,
                        source="ai",
                    )
                )

            offset = 0.0
            if s_session.started_at:
                sa = s_session.started_at
                if sa.tzinfo is None:
                    sa = sa.replace(tzinfo=timezone.utc)
                offset = round((datetime.now(timezone.utc) - sa).total_seconds(), 2)

            stream_db.add(
                IntegrityLog(
                    session_id=s_session.id,
                    event_type="ai_prompt_sent",
                    severity="info",
                    details={
                        "turn_index": turn_index,
                        "total_tokens": final_result.total_tokens,
                        "context_before_tokens": opt_before,
                        "context_after_tokens": opt_after,
                        "is_high_consumption": efficiency["is_high_consumption"],
                    },
                    timestamp_offset_seconds=offset,
                )
            )
            stream_db.commit()
            stream_db.refresh(turn)
            stream_db.refresh(s_session)

            done_payload = {
                "turn": {
                    "id": turn.id,
                    "turn_index": turn.turn_index,
                    "user_prompt": turn.user_prompt,
                    "ai_response": turn.ai_response,
                    "prompt_tokens": turn.prompt_tokens,
                    "completion_tokens": turn.completion_tokens,
                    "total_tokens": turn.total_tokens,
                    "estimated_cost": turn.estimated_cost,
                    "context_before_tokens": turn.context_before_tokens,
                    "context_after_tokens": turn.context_after_tokens,
                    "is_debug_phase": turn.is_debug_phase,
                    "is_high_consumption": turn.is_high_consumption,
                    "consumption_reason": turn.consumption_reason,
                    "similarity_score": turn.similarity_score,
                },
                "tokens_used": s_session.tokens_used,
                "token_budget": challenge_budget,
                "debug_tokens_used": s_session.debug_tokens_used,
                "budget_exhausted": s_session.tokens_used >= challenge_budget,
                "extracted_code": extracted_code,
                "current_code": s_session.current_code,
                "hints": efficiency["hints"],
                "context_summarized": opt_summarized,
            }
            save_idempotent_response(stream_db, x_idempotency_key, f"prompt_stream:{session_id}", user_id, done_payload)
            yield f"data: {json.dumps({'type': 'done', 'payload': done_payload})}\n\n"
        finally:
            stream_db.close()

    return StreamingResponse(event_stream(), media_type="text/event-stream")
