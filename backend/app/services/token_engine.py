import difflib
import re
from dataclasses import dataclass
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import AssessmentSession, Challenge, CodeRevision, PromptTurn
from app.services.llm_provider import count_tokens, get_llm_provider


def _tokenize_words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def compute_similarity(a: str, b: str) -> float:
    if not a.strip() or not b.strip():
        return 0.0
    words_a = _tokenize_words(a)
    words_b = _tokenize_words(b)
    jaccard = len(words_a & words_b) / max(1, len(words_a | words_b))
    seq = difflib.SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()
    return round(max(jaccard, seq), 3)


def build_system_instruction(challenge: Challenge, language: str, is_debug: bool) -> str:
    """
    Reduction 1: Cached system instruction.
    Problem statement, language, and constraints live here and are never re-sent as user content.
    """
    base = (
        f"You are a concise coding assistant for an assessment.\n"
        f"Language: {language}\n"
        f"Problem: {challenge.title}\n"
        f"Statement: {challenge.statement}\n"
        f"Constraints: {challenge.constraints}\n"
        f"Guidelines: Keep answers short, direct, and focused on what the candidate asks."
    )
    if is_debug:
        base += (
            "\nDEBUG_PHASE: true\n"
            "A deterministic bug has been injected into the candidate's code. "
            "Never output the complete fixed solution unprompted; give targeted diagnostic guidance "
            "only for what the candidate explicitly asks."
        )
    return base


@dataclass
class OptimizedContext:
    system_instruction: str
    messages: list[dict[str, str]]
    context_before_tokens: int
    context_after_tokens: int
    summarized: bool
    summary_text: str


async def build_optimized_context(
    db: Session,
    session: AssessmentSession,
    challenge: Challenge,
    new_prompt: str,
) -> OptimizedContext:
    settings = get_settings()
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

    system_instruction = build_system_instruction(
        challenge, session.language, session.bug_injected
    )

    # Calculate unreduced baseline ("before") tokens:
    # full problem statement repeated + all turns verbatim + full code history
    unreduced_parts = [
        challenge.statement,
        challenge.constraints,
        *[f"User: {t.user_prompt}\nAssistant: {t.ai_response}" for t in turns],
        *[r.code for r in revisions],
        new_prompt,
    ]
    context_before_tokens = count_tokens("\n".join(unreduced_parts))

    # Reduction 2: Conversation summarization after CONTEXT_SUMMARIZE_AFTER_TURNS
    summary_text = session.context_summary or ""
    summarized = False
    recent_turns = turns
    threshold = settings.CONTEXT_SUMMARIZE_AFTER_TURNS
    if len(turns) >= threshold:
        older = turns[:-2]
        recent_turns = turns[-2:]
        if older and len(older) > session.turns_summarized_count:
            digest_lines = [
                f"Turn {t.turn_index}: asked '{t.user_prompt[:80]}' (pass_rate={t.pass_rate_after})"
                for t in older
            ]
            candidate_summary = "Prior conversation summary:\n" + "\n".join(digest_lines)
            # Use LLM summarizer if key is configured; otherwise concise deterministic summary
            provider, model, api_key = get_llm_provider("candidate")
            if api_key:
                try:
                    res = await provider.generate(
                        messages=[{"role": "user", "content": "Summarize these turns in 3 concise bullet points:\n" + "\n".join(digest_lines)}],
                        system_instruction="Summarize coding conversation concisely.",
                        model=model,
                        api_key=api_key,
                        max_tokens=160,
                    )
                    candidate_summary = res.text.strip() or candidate_summary
                except Exception:
                    pass
            summary_text = candidate_summary
            session.context_summary = summary_text
            session.turns_summarized_count = len(older)
            summarized = True

    # Reduction 3: Current-code-only context + latest diff
    latest_diff = revisions[-1].diff_from_prev if revisions else ""
    code_context = f"Current code ({session.language}):\n```\n{session.current_code}\n```"
    if latest_diff:
        code_context += f"\nRecent diff:\n```diff\n{latest_diff[:600]}\n```"

    messages: list[dict[str, str]] = []
    if summary_text:
        messages.append({"role": "user", "content": f"[Context summary]\n{summary_text}"})
    for t in recent_turns:
        messages.append({"role": "user", "content": t.user_prompt})
        if t.ai_response:
            messages.append({"role": "assistant", "content": t.ai_response})

    user_message = f"{code_context}\n\nRequest: {new_prompt}"
    messages.append({"role": "user", "content": user_message})

    context_after_tokens = count_tokens(
        system_instruction + "\n" + "\n".join(m["content"] for m in messages)
    )
    # Guarantee after <= before when savings apply
    if context_after_tokens > context_before_tokens:
        context_before_tokens = context_after_tokens

    return OptimizedContext(
        system_instruction=system_instruction,
        messages=messages,
        context_before_tokens=context_before_tokens,
        context_after_tokens=context_after_tokens,
        summarized=summarized or bool(summary_text),
        summary_text=summary_text,
    )


def analyze_prompt_efficiency(
    db: Session,
    session: AssessmentSession,
    challenge: Challenge,
    draft_prompt: str,
    projected_turn_tokens: int | None = None,
) -> dict:
    settings = get_settings()
    turns = (
        db.query(PromptTurn)
        .filter(PromptTurn.session_id == session.id)
        .order_by(PromptTurn.turn_index.asc())
        .all()
    )

    draft_tokens = count_tokens(draft_prompt)
    running_avg = (
        sum(t.total_tokens for t in turns) / len(turns)
        if turns
        else 0.0
    )

    # Similarity against prior prompts
    max_sim = 0.0
    for t in turns:
        max_sim = max(max_sim, compute_similarity(draft_prompt, t.user_prompt))

    # Specific consumption reasons & hints
    hints: list[str] = []
    consumption_reason: str | None = None
    is_high_consumption = False

    statement_overlap = compute_similarity(draft_prompt, challenge.statement)
    code_overlap = compute_similarity(draft_prompt, session.current_code) if len(draft_prompt) > 60 else 0.0

    if statement_overlap > 0.45 or len(draft_prompt) > 400 and challenge.title.lower() in draft_prompt.lower():
        is_high_consumption = True
        consumption_reason = f"You re-pasted the problem statement, {draft_tokens} draft tokens"
        hints.append("Problem statement is already in context")
    elif code_overlap > 0.55:
        is_high_consumption = True
        consumption_reason = f"You pasted code that is already in the editor, {draft_tokens} draft tokens"
        hints.append("Reference the previous code instead of pasting it")

    if max_sim >= settings.SIMILARITY_THRESHOLD:
        hints.append("This prompt is nearly identical to an earlier prompt; add new constraints or failing test details")

    effective_tokens = projected_turn_tokens if projected_turn_tokens is not None else (draft_tokens + 220)
    if running_avg > 0 and effective_tokens > running_avg * settings.HIGH_CONSUMPTION_MULTIPLIER:
        is_high_consumption = True
        if not consumption_reason:
            ratio = round(effective_tokens / running_avg, 1)
            consumption_reason = f"Prompt is {ratio}x your running average ({effective_tokens} tokens)"

    if draft_tokens > 180 and "?" not in draft_prompt and "constraint" not in draft_prompt.lower():
        hints.append("Ask one specific question")
    if not hints:
        hints.append("State expected edge cases and complexity to keep prompts concise")

    return {
        "draft_tokens": draft_tokens,
        "estimated_turn_tokens": effective_tokens,
        "running_average": round(running_avg, 1),
        "max_similarity": max_sim,
        "is_high_consumption": is_high_consumption,
        "consumption_reason": consumption_reason,
        "hints": hints[:3],
    }
