import json
import re
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models import (
    AssessmentSession,
    Challenge,
    Profile,
    PromptTurn,
    Scorecard,
    TestRun,
)
from app.services.llm_provider import get_llm_provider
from app.services.sandbox import execute_tests

PROMPT_QUALITY_CRITERIA = [
    "Clarity of instructions",
    "Correct problem understanding",
    "Specificity of requirements",
    "Constraints mentioned",
    "Input/output expectations",
    "Edge cases considered",
    "Technical accuracy",
    "Algorithm or optimization requirements",
]


def _heuristic_prompt_quality(turns: list[PromptTurn], challenge: Challenge) -> tuple[float, list[dict], list[str]]:
    if not turns:
        breakdown = [{"criterion": c, "score": 0.0, "max": 5} for c in PROMPT_QUALITY_CRITERIA]
        return 0.0, breakdown, ["No AI prompts were submitted (-40)."]

    combined = " ".join(t.user_prompt.lower() for t in turns)
    avg_len = sum(len(t.user_prompt.split()) for t in turns) / len(turns)
    rep_count = sum(1 for t in turns if t.similarity_score >= 0.85)

    has_constraints = any(k in combined for k in ["o(n", "complexity", "time", "space", "constraint", "memory", "limit"])
    has_io = any(k in combined for k in ["return", "input", "output", "solve(", "list", "array", "bool"])
    has_edge = any(k in combined for k in ["edge", "empty", "negative", "duplicate", "tie", "k=1", "zero", "null"])
    has_algo = any(k in combined for k in ["counter", "hash", "map", "heap", "stack", "ordereddict", "sort", "dict"])

    scores = {
        "Clarity of instructions": 4.5 if avg_len >= 10 else 2.5,
        "Correct problem understanding": 4.5 if (challenge.title.split()[0].lower() in combined or has_io) else 3.0,
        "Specificity of requirements": 4.5 if avg_len >= 12 and rep_count == 0 else (2.5 if rep_count else 3.0),
        "Constraints mentioned": 4.5 if has_constraints else 2.0,
        "Input/output expectations": 4.5 if has_io else 2.5,
        "Edge cases considered": 4.5 if has_edge else 2.0,
        "Technical accuracy": 4.5 if has_algo else 3.0,
        "Algorithm or optimization requirements": 4.5 if (has_algo and has_constraints) else (3.5 if has_algo else 2.0),
    }

    if rep_count > 0:
        scores["Specificity of requirements"] = max(1.0, scores["Specificity of requirements"] - rep_count * 1.0)
        scores["Clarity of instructions"] = max(1.5, scores["Clarity of instructions"] - rep_count * 0.5)

    breakdown = [
        {"criterion": c, "score": round(scores[c], 1), "max": 5}
        for c in PROMPT_QUALITY_CRITERIA
    ]
    total = round(sum(item["score"] for item in breakdown), 1)
    deductions = [
        f"{item['criterion']}: -{round(5 - item['score'], 1)} (incomplete or implicit detail)"
        for item in breakdown
        if item["score"] < 4.5
    ]
    if rep_count > 0:
        deductions.append(f"Repeated/similar prompts detected ({rep_count}x)")
    return min(40.0, total), breakdown, deductions


async def _judge_prompt_quality(
    turns: list[PromptTurn], challenge: Challenge
) -> tuple[float, list[dict], str]:
    base_score, breakdown, deductions = _heuristic_prompt_quality(turns, challenge)
    provider, model, api_key = get_llm_provider("judge")

    if api_key and turns:
        prompt_summary = "\n".join(
            f"Turn {t.turn_index} (tokens={t.total_tokens}, sim={t.similarity_score}, pass_after={t.pass_rate_after}): {t.user_prompt}"
            for t in turns
        )
        judge_prompt = (
            f"Challenge: {challenge.title}\nConstraints: {challenge.constraints}\n"
            f"Candidate Prompts:\n{prompt_summary}\n\n"
            "Score each of the 8 criteria from 0 to 5 (sum max 40). "
            "Return strict JSON: {\"breakdown\": [{\"criterion\": str, \"score\": float, \"max\": 5}], \"deductions\": [str]}."
        )
        try:
            res = await provider.generate(
                messages=[{"role": "user", "content": judge_prompt}],
                system_instruction="You are a strict technical assessment rubric grader. Output valid JSON only.",
                model=model,
                api_key=api_key,
                max_tokens=500,
            )
            m = re.search(r"\{[\s\S]*\}", res.text)
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed.get("breakdown"), list) and len(parsed["breakdown"]) == 8:
                    llm_total = round(sum(min(5.0, max(0.0, float(x["score"]))) for x in parsed["breakdown"]), 1)
                    # Blend LLM judge (70%) + deterministic heuristics (30%)
                    blended = round(llm_total * 0.7 + base_score * 0.3, 1)
                    breakdown = parsed["breakdown"]
                    llm_deds = [str(d) for d in parsed.get("deductions", []) if str(d).strip()]
                    if llm_deds:
                        deductions = llm_deds
                    base_score = min(40.0, blended)
        except Exception:
            pass

    band = (
        "excellent, precise, detailed"
        if base_score >= 36
        else "good with minor gaps"
        if base_score >= 26
        else "average, missing important details"
        if base_score >= 16
        else "vague or incomplete"
    )
    ded_text = "; ".join(deductions) if deductions else "No deductions."
    reason = f"Score {base_score}/40. Reason: Band '{band}'. Deductions: {ded_text}"
    return base_score, breakdown, reason


def _score_prompt_improvement(turns: list[PromptTurn], similarity_threshold: float) -> tuple[float, str]:
    if not turns:
        return 0.0, "Score 0.0/10. Reason: No prompts recorded (-10)."
    if len(turns) == 1:
        pr = turns[0].pass_rate_after or 0.0
        score = 8.0 if pr >= 1.0 else 6.0
        ded = 10.0 - score
        return score, (
            f"Score {score}/10. Reason: Single prompt reached {round(pr * 100)}% pass rate. "
            f"Deductions: -{ded} for limited multi-turn refinement signal."
        )

    score = 7.5
    deductions: list[str] = []
    positives: list[str] = []

    dups = sum(1 for t in turns if t.similarity_score >= similarity_threshold)
    wasteful = sum(1 for t in turns if t.is_high_consumption)

    # Check pass-rate progression
    rates = [t.pass_rate_after for t in turns if t.pass_rate_after is not None]
    if len(rates) >= 2 and rates[-1] > rates[0]:
        score += 2.0
        positives.append(f"pass rate improved from {round(rates[0]*100)}% to {round(rates[-1]*100)}%")

    # Check if later prompts added specific debugging/edge terms
    later_text = " ".join(t.user_prompt.lower() for t in turns[1:])
    if any(k in later_text for k in ["edge", "fix", "fail", "bug", "slice", "tie", "negative", "constraint"]):
        score += 0.5
        positives.append("later prompts targeted specific failures or constraints")

    if dups > 0:
        pen = min(5.0, dups * 2.0)
        score -= pen
        deductions.append(f"-{pen} for {dups} near-duplicate/repetitive prompt(s)")
    if wasteful > 0:
        pen = min(2.5, wasteful * 1.0)
        score -= pen
        deductions.append(f"-{pen} for {wasteful} high-consumption/redundant prompt(s)")

    if len(rates) >= 2 and rates[-1] <= rates[0] and rates[-1] < 1.0:
        score -= 1.5
        deductions.append("-1.5 for failing to improve test pass rate across iterations")

    final = round(max(0.0, min(10.0, score)), 1)
    pos_txt = ", ".join(positives) if positives else "basic iterative prompting"
    ded_txt = "; ".join(deductions) if deductions else "No deductions."
    return final, f"Score {final}/10. Reason: Observed {pos_txt}. Deductions: {ded_txt}"


async def _generate_personalized_tips(
    session: AssessmentSession,
    challenge: Challenge,
    turns: list[PromptTurn],
    pq_score: float,
    pi_score: float,
    tc_score: float,
    db_score: float,
    eff_rating: str,
) -> tuple[list[str], list[str], list[str]]:
    provider, model, api_key = get_llm_provider("judge")

    turn_digest = [
        f"T{t.turn_index} ({t.total_tokens} tok, sim={t.similarity_score}, debug={t.is_debug_phase}, high_cost={t.is_high_consumption}): {t.user_prompt[:110]}"
        for t in turns
    ]
    if api_key:
        prompt = (
            f"Candidate solved '{challenge.title}' using {session.tokens_used}/{challenge.token_budget} tokens "
            f"across {len(turns)} prompts. Scores: PQ={pq_score}/40, PI={pi_score}/10, Tests={tc_score}/30, Debug={db_score}/20, Efficiency={eff_rating}.\n"
            f"Prompt history:\n" + "\n".join(turn_digest) + "\n\n"
            "Return strict JSON with keys: "
            "\"strengths\" (2 specific strings referencing actual candidate behavior), "
            "\"improvements\" (2 specific evidence-based strings), "
            "\"tips\" (3 personalized AI prompting tips referencing specific turns/tokens from this session)."
        )
        try:
            res = await provider.generate(
                messages=[{"role": "user", "content": prompt}],
                system_instruction="You write concise, evidence-based developer feedback. Output valid JSON only.",
                model=model,
                api_key=api_key,
                max_tokens=450,
            )
            m = re.search(r"\{[\s\S]*\}", res.text)
            if m:
                parsed = json.loads(m.group(0))
                s = [str(x) for x in parsed.get("strengths", [])][:3]
                imp = [str(x) for x in parsed.get("improvements", [])][:3]
                tips = [str(x) for x in parsed.get("tips", [])][:3]
                if s and imp and tips:
                    return s, imp, tips
        except Exception:
            pass

    # Deterministic session-specific synthesis when no external judge key is set
    strengths: list[str] = []
    improvements: list[str] = []
    tips: list[str] = []

    if tc_score >= 24:
        strengths.append(
            f"Reached {tc_score}/30 on pre-bug public and hidden test cases for {challenge.title}."
        )
    else:
        strengths.append(
            f"Initiated solution structure in {session.language} across {len(turns)} prompt turn(s)."
        )
    if db_score >= 16:
        strengths.append(
            f"Isolated and fixed the injected bug using {session.debug_tokens_used} debug tokens."
        )
    elif session.tokens_used <= challenge.token_budget * 0.5:
        strengths.append(
            f"Kept total token spend disciplined at {session.tokens_used} of {challenge.token_budget} tokens."
        )

    high_turns = [t for t in turns if t.is_high_consumption]
    dup_turns = [t for t in turns if t.similarity_score >= 0.85]
    if high_turns:
        improvements.append(
            f"Reduce high-consumption prompts: Turn #{high_turns[0].turn_index} consumed {high_turns[0].total_tokens} tokens ({high_turns[0].consumption_reason or 'oversized request'})."
        )
    if dup_turns:
        improvements.append(
            f"Avoid repeating similar instructions (Turn #{dup_turns[0].turn_index} had {int(dup_turns[0].similarity_score * 100)}% overlap with an earlier prompt)."
        )
    if db_score < 16:
        improvements.append(
            f"Strengthen root-cause isolation during debugging (scored {db_score}/20 using {session.debug_tokens_used} debug tokens)."
        )
    if not improvements:
        improvements.append(
            f"Specify all edge-case invariants in Turn #1 to tighten Prompt Quality from {pq_score}/40 toward 40/40."
        )

    # Personalized tips grounded in the candidate's actual turns & token counts
    first_prompt_snippet = turns[0].user_prompt[:55].replace("\n", " ") if turns else "initial prompt"
    avg_tok = round(session.tokens_used / max(1, len(turns)))
    tips.append(
        f"In {challenge.title}, your average turn used {avg_tok} tokens (total {session.tokens_used}/{challenge.token_budget}); narrow prompts to a single failing assertion rather than full-file requests."
    )
    if high_turns:
        tips.append(
            f"Trim redundant context like in Turn #{high_turns[0].turn_index} ({high_turns[0].total_tokens} tokens) because the problem statement and latest code diff are already cached."
        )
    else:
        tips.append(
            f"Build on your Turn #1 framing ('{first_prompt_snippet}...') by listing boundary inputs upfront (e.g., duplicates, negatives, k=1)."
        )
    if session.bug_injected:
        tips.append(
            f"During the debug phase ({session.debug_tokens_used} tokens spent), inspect the failing test delta and ask the AI about the exact faulty line instead of broad rewrites."
        )
    else:
        tips.append(
            "Verify all public tests early so you reserve budget and time for the post-pass bug injection phase."
        )

    return strengths, improvements, tips


async def evaluate_and_create_scorecard(
    db: Session,
    session: AssessmentSession,
    challenge: Challenge,
    candidate: Profile,
) -> Scorecard:
    settings = get_settings()
    existing = db.query(Scorecard).filter(Scorecard.session_id == session.id).first()
    if existing:
        return existing

    turns = (
        db.query(PromptTurn)
        .filter(PromptTurn.session_id == session.id)
        .order_by(PromptTurn.turn_index.asc())
        .all()
    )

    all_tests = (challenge.public_tests or []) + (challenge.hidden_tests or [])
    pre_bug_target = session.pre_bug_code if session.pre_bug_code is not None else session.current_code
    pre_bug_exec = execute_tests(pre_bug_target, session.language, all_tests)

    db.add(
        TestRun(
            session_id=session.id,
            phase="hidden_pre_bug",
            passed_count=pre_bug_exec["passed_count"],
            total_count=pre_bug_exec["total_count"],
            results=pre_bug_exec["results"],
            triggered_by="submission",
        )
    )

    tc_score = round((pre_bug_exec["passed_count"] / max(1, pre_bug_exec["total_count"])) * 30.0, 1)
    failed_pre = [r["name"] for r in pre_bug_exec["results"] if not r.get("passed")]
    tc_ded = (
        f"Failed {len(failed_pre)} test(s): {', '.join(failed_pre[:4])}."
        if failed_pre
        else "No deductions; all public and hidden cases passed."
    )
    tc_reason = (
        f"Score {tc_score}/30. Reason: Passed {pre_bug_exec['passed_count']}/{pre_bug_exec['total_count']} "
        f"public and hidden tests on pre-bug solution. Deductions: {tc_ded}"
    )

    # Debug phase scoring (20 marks)
    if session.bug_injected:
        post_exec = execute_tests(session.current_code, session.language, all_tests)
        db.add(
            TestRun(
                session_id=session.id,
                phase="hidden_post_bug",
                passed_count=post_exec["passed_count"],
                total_count=post_exec["total_count"],
                results=post_exec["results"],
                triggered_by="submission",
            )
        )
        raw_debug = (post_exec["passed_count"] / max(1, post_exec["total_count"])) * 20.0
        penalty_limit = (settings.DEBUG_TOKEN_PENALTY_PERCENT / 100.0) * challenge.token_budget
        penalty = 2.0 if session.debug_tokens_used > penalty_limit else 0.0
        db_score = round(max(0.0, raw_debug - penalty), 1)
        failed_post = [r["name"] for r in post_exec["results"] if not r.get("passed")]
        deds = []
        if failed_post:
            deds.append(f"failed {len(failed_post)} post-fix test(s): {', '.join(failed_post[:3])}")
        if penalty > 0:
            deds.append(
                f"-{penalty} efficiency penalty (debug tokens {session.debug_tokens_used} exceeded {settings.DEBUG_TOKEN_PENALTY_PERCENT}% of budget)"
            )
        ded_str = "; ".join(deds) if deds else "No deductions; bug root cause fixed and verified."
        db_reason = (
            f"Score {db_score}/20. Reason: Passed {post_exec['passed_count']}/{post_exec['total_count']} "
            f"tests after bug injection ({session.debug_tokens_used} debug tokens). Deductions: {ded_str}"
        )
    else:
        db_score = 0.0
        db_reason = (
            "Score 0.0/20. Reason: Debug phase was not reached because full public tests did not pass before submission. "
            "Deductions: -20 for unreached bug-fix verification."
        )

    pq_score, pq_breakdown, pq_reason = await _judge_prompt_quality(turns, challenge)
    pi_score, pi_reason = _score_prompt_improvement(turns, settings.SIMILARITY_THRESHOLD)

    total_score = round(pq_score + pi_score + tc_score + db_score, 1)
    passed = total_score >= settings.PASS_THRESHOLD

    # Informational token efficiency rating
    ratio = session.tokens_used / max(1, challenge.token_budget)
    high_count = sum(1 for t in turns if t.is_high_consumption)
    dup_count = sum(1 for t in turns if t.similarity_score >= settings.SIMILARITY_THRESHOLD)
    if ratio <= 0.45 and high_count == 0 and dup_count == 0:
        eff_rating = "Excellent"
    elif ratio <= 0.70 and dup_count == 0:
        eff_rating = "Good"
    elif ratio <= 0.90:
        eff_rating = "Average"
    else:
        eff_rating = "Poor"

    eff_analysis = (
        f"Used {session.tokens_used}/{challenge.token_budget} tokens ({round(ratio * 100)}%) "
        f"across {len(turns)} requests; {high_count} high-consumption warning(s), {dup_count} repetitive prompt(s)."
    )

    strengths, improvements, tips = await _generate_personalized_tips(
        session, challenge, turns, pq_score, pi_score, tc_score, db_score, eff_rating
    )

    scorecard = Scorecard(
        session_id=session.id,
        prompt_quality_score=pq_score,
        prompt_quality_reason=pq_reason,
        prompt_quality_breakdown=pq_breakdown,
        prompt_improvement_score=pi_score,
        prompt_improvement_reason=pi_reason,
        test_cases_score=tc_score,
        test_cases_reason=tc_reason,
        debug_score=db_score,
        debug_reason=db_reason,
        total_score=total_score,
        passed=passed,
        token_efficiency_rating=eff_rating,
        token_efficiency_analysis=eff_analysis,
        strengths=strengths,
        improvements=improvements,
        personalized_tips=tips,
        overrides={},
        emailed_at=datetime.now(timezone.utc),
    )
    db.add(scorecard)
    db.commit()
    db.refresh(scorecard)
    return scorecard
