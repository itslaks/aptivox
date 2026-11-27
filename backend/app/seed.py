from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.config import get_settings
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

RUBRIC_DEFINITION = {
    "total_marks": 100,
    "components": [
        {
            "key": "prompt_quality",
            "label": "Prompt Quality",
            "max_marks": 40,
            "criteria": [
                "Clarity of instructions",
                "Correct problem understanding",
                "Specificity of requirements",
                "Constraints mentioned",
                "Input/output expectations",
                "Edge cases considered",
                "Technical accuracy",
                "Algorithm or optimization requirements",
            ],
        },
        {
            "key": "prompt_improvement",
            "label": "Prompt Improvement",
            "max_marks": 10,
            "criteria": [
                "Added new constraints or edge cases",
                "Used test failures and AI feedback",
                "Avoided repetition and superficial rewording",
                "Positive test pass-rate delta across prompts",
            ],
        },
        {
            "key": "test_cases",
            "label": "Test Cases",
            "max_marks": 30,
            "criteria": [
                "Public + hidden pass rate on pre-bug solution",
                "Edge-case coverage and robustness",
            ],
        },
        {
            "key": "debug",
            "label": "Debug Test Cases",
            "max_marks": 20,
            "criteria": [
                "Post-fix pass rate across all tests",
                "Debugging efficiency and token discipline",
            ],
        },
    ],
}


def get_seed_challenges() -> list[dict]:
    return [
        {
            "id": "chal-two-sum",
            "slug": "two-sum",
            "title": "Two Sum",
            "difficulty": "easy",
            "statement": (
                "Given an array of integers `nums` and an integer `target`, return indices of the "
                "two numbers such that they add up to `target`. Assume each input has exactly one solution, "
                "and you may not use the same element twice."
            ),
            "constraints": "2 <= len(nums) <= 10^4; -10^9 <= nums[i], target <= 10^9; O(n) expected time.",
            "sample_io": [
                {"input": "nums = [2, 7, 11, 15], target = 9", "output": "[0, 1]"},
                {"input": "nums = [3, 2, 4], target = 6", "output": "[1, 2]"},
            ],
            "languages": ["python", "javascript"],
            "starter_code": {
                "python": "def solve(nums: list[int], target: int) -> list[int]:\n    # Write your solution\n    return []\n",
                "javascript": "function solve(nums, target) {\n  // Write your solution\n  return [];\n}\n",
            },
            "public_tests": [
                {"id": "ts-p1", "name": "Basic pair", "args": [[2, 7, 11, 15], 9], "expected": [0, 1]},
                {"id": "ts-p2", "name": "Middle pair", "args": [[3, 2, 4], 6], "expected": [1, 2]},
                {"id": "ts-p3", "name": "Duplicate values", "args": [[3, 3], 6], "expected": [0, 1]},
                {"id": "ts-p4", "name": "Negative numbers", "args": [[-3, 4, 3, 90], 0], "expected": [0, 2]},
                {"id": "ts-p5", "name": "Zero sum", "args": [[0, 4, 3, 0], 0], "expected": [0, 3]},
            ],
            "hidden_tests": [
                {"id": "ts-h1", "name": "End indices", "args": [[1, 5, 8, 12], 20], "expected": [2, 3]},
                {"id": "ts-h2", "name": "Mixed negatives", "args": [[-10, -3, 7, 15], 5], "expected": [0, 3]},
                {"id": "ts-h3", "name": "Large values", "args": [[1000000, 500000, -500000], 0], "expected": [1, 2]},
                {"id": "ts-h4", "name": "Two elements", "args": [[5, -5], 0], "expected": [0, 1]},
                {"id": "ts-h5", "name": "Duplicate non-target", "args": [[2, 5, 5, 11], 10], "expected": [1, 2]},
            ],
            "reference_solution": {
                "python": (
                    "def solve(nums: list[int], target: int) -> list[int]:\n"
                    "    seen = {}\n"
                    "    for i, val in enumerate(nums):\n"
                    "        need = target - val\n"
                    "        if need in seen:\n"
                    "            return [seen[need], i]\n"
                    "        seen[val] = i\n"
                    "    return []\n"
                ),
                "javascript": (
                    "function solve(nums, target) {\n"
                    "  const seen = new Map();\n"
                    "  for (let i = 0; i < nums.length; i++) {\n"
                    "    const need = target - nums[i];\n"
                    "    if (seen.has(need)) return [seen.get(need), i];\n"
                    "    seen.set(nums[i], i);\n"
                    "  }\n"
                    "  return [];\n"
                    "}\n"
                ),
            },
            "bug_mutations": [
                {
                    "id": "ts-bug-1",
                    "name": "Off-by-one return index",
                    "description": "Shifts the returned index by +1.",
                    "target_language": "python",
                    "find": "return [seen[need], i]",
                    "replace": "return [seen[need], i + 1]",
                },
                {
                    "id": "ts-bug-2",
                    "name": "Swapped complement subtraction",
                    "description": "Reverses target - val to val - target.",
                    "target_language": "python",
                    "find": "target - val",
                    "replace": "val - target",
                },
            ],
            "time_limit_minutes": 30,
            "token_budget": 8000,
        },
        {
            "id": "chal-valid-parens",
            "slug": "valid-parentheses",
            "title": "Valid Parentheses",
            "difficulty": "easy",
            "statement": (
                "Given a string `s` containing just the characters '(', ')', '{', '}', '[' and ']', "
                "determine if the input string is valid. Open brackets must be closed by the same type "
                "of brackets in the correct order."
            ),
            "constraints": "1 <= len(s) <= 10^4; s consists only of bracket characters.",
            "sample_io": [
                {"input": 's = "()[]{}"', "output": "true"},
                {"input": 's = "(]"', "output": "false"},
            ],
            "languages": ["python", "javascript"],
            "starter_code": {
                "python": "def solve(s: str) -> bool:\n    # Write your solution\n    return False\n",
                "javascript": "function solve(s) {\n  // Write your solution\n  return false;\n}\n",
            },
            "public_tests": [
                {"id": "vp-p1", "name": "Single pair", "args": ["()"], "expected": True},
                {"id": "vp-p2", "name": "All types", "args": ["()[]{}"], "expected": True},
                {"id": "vp-p3", "name": "Mismatch", "args": ["(]"], "expected": False},
                {"id": "vp-p4", "name": "Unclosed opener", "args": ["(()"], "expected": False},
                {"id": "vp-p5", "name": "Nested", "args": ["{[]}"], "expected": True},
            ],
            "hidden_tests": [
                {"id": "vp-h1", "name": "Single open", "args": ["("], "expected": False},
                {"id": "vp-h2", "name": "Single close", "args": ["]"], "expected": False},
                {"id": "vp-h3", "name": "Deep nesting", "args": ["((({{{[[[]]]}}})))"], "expected": True},
                {"id": "vp-h4", "name": "Extra closing", "args": ["()())"], "expected": False},
                {"id": "vp-h5", "name": "Empty string", "args": [""], "expected": True},
            ],
            "reference_solution": {
                "python": (
                    "def solve(s: str) -> bool:\n"
                    "    pairs = {')': '(', ']': '[', '}': '{'}\n"
                    "    stack = []\n"
                    "    for ch in s:\n"
                    "        if ch in pairs:\n"
                    "            if not stack or stack.pop() != pairs[ch]:\n"
                    "                return False\n"
                    "        else:\n"
                    "            stack.append(ch)\n"
                    "    return len(stack) == 0\n"
                ),
                "javascript": (
                    "function solve(s) {\n"
                    "  const pairs = { ')': '(', ']': '[', '}': '{' };\n"
                    "  const stack = [];\n"
                    "  for (const ch of s) {\n"
                    "    if (pairs[ch]) {\n"
                    "      if (stack.pop() !== pairs[ch]) return false;\n"
                    "    } else {\n"
                    "      stack.push(ch);\n"
                    "    }\n"
                    "  }\n"
                    "  return stack.length === 0;\n"
                    "}\n"
                ),
            },
            "bug_mutations": [
                {
                    "id": "vp-bug-1",
                    "name": "Missing final stack emptiness check",
                    "description": "Always returns True after loop even with unclosed openers.",
                    "target_language": "python",
                    "find": "return len(stack) == 0",
                    "replace": "return True",
                },
            ],
            "time_limit_minutes": 30,
            "token_budget": 8000,
        },
        {
            "id": "chal-top-k-frequent",
            "slug": "top-k-frequent-elements",
            "title": "Top-K Frequent Elements",
            "difficulty": "medium",
            "statement": (
                "Given an integer array `nums` and an integer `k`, return the `k` most frequent elements. "
                "Return the elements sorted by frequency descending (and ascending value on ties for deterministic comparison)."
            ),
            "constraints": "1 <= len(nums) <= 10^5; 1 <= k <= unique(nums); O(n log n) or O(n) time.",
            "sample_io": [
                {"input": "nums = [1, 1, 1, 2, 2, 3], k = 2", "output": "[1, 2]"},
                {"input": "nums = [1], k = 1", "output": "[1]"},
            ],
            "languages": ["python", "javascript"],
            "starter_code": {
                "python": "def solve(nums: list[int], k: int) -> list[int]:\n    # Return the k most frequent elements\n    return []\n",
                "javascript": "function solve(nums, k) {\n  // Return the k most frequent elements\n  return [];\n}\n",
            },
            "public_tests": [
                {"id": "tk-p1", "name": "Standard case", "args": [[1, 1, 1, 2, 2, 3], 2], "expected": [1, 2]},
                {"id": "tk-p2", "name": "Single element", "args": [[1], 1], "expected": [1]},
                {"id": "tk-p3", "name": "Negative values", "args": [[-1, -1, 2, 2, 2, 3], 2], "expected": [2, -1]},
                {"id": "tk-p4", "name": "All unique k=2", "args": [[5, 3, 1], 2], "expected": [1, 3]},
                {"id": "tk-p5", "name": "Dominant element", "args": [[4, 1, -1, 2, -1, 2, 3], 2], "expected": [-1, 2]},
            ],
            "hidden_tests": [
                {"id": "tk-h1", "name": "k equals unique count", "args": [[7, 7, 8, 9, 9, 9], 3], "expected": [9, 7, 8]},
                {"id": "tk-h2", "name": "Zeros and negatives", "args": [[0, 0, 0, -5, -5, 10], 2], "expected": [0, -5]},
                {"id": "tk-h3", "name": "Large frequency gap", "args": [[10, 10, 10, 10, 20, 30, 30], 1], "expected": [10]},
                {"id": "tk-h4", "name": "Tie breaking order", "args": [[4, 4, 2, 2, 9], 2], "expected": [2, 4]},
                {"id": "tk-h5", "name": "Single repeated array", "args": [[99, 99, 99], 1], "expected": [99]},
            ],
            "reference_solution": {
                "python": (
                    "from collections import Counter\n\n"
                    "def solve(nums: list[int], k: int) -> list[int]:\n"
                    "    counts = Counter(nums)\n"
                    "    ordered = sorted(counts.items(), key=lambda x: (-x[1], x[0]))\n"
                    "    return [item[0] for item in ordered[:k]]\n"
                ),
                "javascript": (
                    "function solve(nums, k) {\n"
                    "  const counts = new Map();\n"
                    "  for (const n of nums) counts.set(n, (counts.get(n) || 0) + 1);\n"
                    "  return [...counts.entries()]\n"
                    "    .sort((a, b) => (b[1] - a[1]) || (a[0] - b[0]))\n"
                    "    .slice(0, k)\n"
                    "    .map(([val]) => val);\n"
                    "}\n"
                ),
            },
            "bug_mutations": [
                {
                    "id": "tk-bug-1",
                    "name": "Off-by-one slice on k",
                    "description": "Slices [:k - 1] instead of [:k], dropping the k-th most frequent item.",
                    "target_language": "python",
                    "find": "[:k]",
                    "replace": "[:k - 1]",
                },
                {
                    "id": "tk-bug-2",
                    "name": "Inverted frequency sort",
                    "description": "Sorts ascending by frequency instead of descending.",
                    "target_language": "python",
                    "find": "-x[1]",
                    "replace": "x[1]",
                },
            ],
            "time_limit_minutes": 30,
            "token_budget": 12000,
        },
        {
            "id": "chal-lru-cache",
            "slug": "lru-cache",
            "title": "LRU Cache",
            "difficulty": "hard",
            "statement": (
                "Implement an LRUCache runner function `solve(capacity, ops)` where `ops` is a list of "
                "`['put', key, value]` or `['get', key]` operations. Return a list of outputs for each `get` "
                "operation (-1 if missing) in O(1) average time per operation."
            ),
            "constraints": "1 <= capacity <= 3000; 0 <= key, value <= 10^4; up to 10^5 operations.",
            "sample_io": [
                {
                    "input": "capacity = 2, ops = [['put',1,1],['put',2,2],['get',1],['put',3,3],['get',2]]",
                    "output": "[1, -1]",
                }
            ],
            "languages": ["python", "javascript"],
            "starter_code": {
                "python": "def solve(capacity: int, ops: list[list]) -> list[int]:\n    # Implement LRU cache simulation\n    return []\n",
                "javascript": "function solve(capacity, ops) {\n  // Implement LRU cache simulation\n  return [];\n}\n",
            },
            "public_tests": [
                {
                    "id": "lru-p1",
                    "name": "Eviction order",
                    "args": [2, [["put", 1, 1], ["put", 2, 2], ["get", 1], ["put", 3, 3], ["get", 2]]],
                    "expected": [1, -1],
                },
                {
                    "id": "lru-p2",
                    "name": "Update existing key refreshes recency",
                    "args": [2, [["put", 1, 1], ["put", 2, 2], ["put", 1, 10], ["put", 3, 3], ["get", 1], ["get", 2]]],
                    "expected": [10, -1],
                },
                {
                    "id": "lru-p3",
                    "name": "Capacity 1",
                    "args": [1, [["put", 2, 1], ["get", 2], ["put", 3, 2], ["get", 2], ["get", 3]]],
                    "expected": [1, -1, 2],
                },
                {
                    "id": "lru-p4",
                    "name": "Miss on empty",
                    "args": [2, [["get", 99]]],
                    "expected": [-1],
                },
                {
                    "id": "lru-p5",
                    "name": "Get refreshes before eviction",
                    "args": [2, [["put", 1, 1], ["put", 2, 2], ["get", 1], ["put", 3, 3], ["get", 3], ["get", 1]]],
                    "expected": [1, 3, 1],
                },
            ],
            "hidden_tests": [
                {
                    "id": "lru-h1",
                    "name": "Overwrite without eviction",
                    "args": [2, [["put", 1, 5], ["put", 1, 6], ["get", 1]]],
                    "expected": [6],
                },
                {
                    "id": "lru-h2",
                    "name": "Repeated gets",
                    "args": [2, [["put", 1, 1], ["put", 2, 2], ["get", 2], ["get", 2], ["put", 3, 3], ["get", 1], ["get", 2]]],
                    "expected": [2, 2, -1, 2],
                },
                {
                    "id": "lru-h3",
                    "name": "Capacity 3 sequence",
                    "args": [3, [["put", 1, 1], ["put", 2, 2], ["put", 3, 3], ["get", 1], ["put", 4, 4], ["get", 2], ["get", 1]]],
                    "expected": [1, -1, 1],
                },
                {
                    "id": "lru-h4",
                    "name": "Zero values",
                    "args": [2, [["put", 1, 0], ["get", 1]]],
                    "expected": [0],
                },
                {
                    "id": "lru-h5",
                    "name": "Sequential eviction",
                    "args": [2, [["put", 1, 1], ["put", 2, 2], ["put", 3, 3], ["put", 4, 4], ["get", 1], ["get", 3], ["get", 4]]],
                    "expected": [-1, 3, 4],
                },
            ],
            "reference_solution": {
                "python": (
                    "from collections import OrderedDict\n\n"
                    "def solve(capacity: int, ops: list[list]) -> list[int]:\n"
                    "    cache = OrderedDict()\n"
                    "    out = []\n"
                    "    for op in ops:\n"
                    "        if op[0] == 'get':\n"
                    "            k = op[1]\n"
                    "            if k not in cache:\n"
                    "                out.append(-1)\n"
                    "            else:\n"
                    "                cache.move_to_end(k)\n"
                    "                out.append(cache[k])\n"
                    "        else:\n"
                    "            k, v = op[1], op[2]\n"
                    "            if k in cache:\n"
                    "                cache.move_to_end(k)\n"
                    "            cache[k] = v\n"
                    "            if len(cache) > capacity:\n"
                    "                cache.popitem(last=False)\n"
                    "    return out\n"
                ),
                "javascript": (
                    "function solve(capacity, ops) {\n"
                    "  const cache = new Map();\n"
                    "  const out = [];\n"
                    "  for (const op of ops) {\n"
                    "    if (op[0] === 'get') {\n"
                    "      const k = op[1];\n"
                    "      if (!cache.has(k)) out.push(-1);\n"
                    "      else { const v = cache.get(k); cache.delete(k); cache.set(k, v); out.push(v); }\n"
                    "    } else {\n"
                    "      const [, k, v] = op;\n"
                    "      if (cache.has(k)) cache.delete(k);\n"
                    "      cache.set(k, v);\n"
                    "      if (cache.size > capacity) cache.delete(cache.keys().next().value);\n"
                    "    }\n"
                    "  }\n"
                    "  return out;\n"
                    "}\n"
                ),
            },
            "bug_mutations": [
                {
                    "id": "lru-bug-1",
                    "name": "Evicts most recently used instead of least",
                    "description": "Calls popitem(last=True) instead of popitem(last=False).",
                    "target_language": "python",
                    "find": "last=False",
                    "replace": "last=True",
                },
            ],
            "time_limit_minutes": 45,
            "token_budget": 17000,
        },
    ]


def seed_database(db: Session) -> None:
    settings = get_settings()
    admin_email = settings.ADMIN_EMAIL.strip().lower()

    # 1. Admin profile
    admin = db.query(Profile).filter(Profile.email == admin_email).first()
    if not admin:
        existing_admin_by_id = db.query(Profile).filter(Profile.id == "usr-admin-1").first()
        if existing_admin_by_id:
            existing_admin_by_id.email = admin_email
            existing_admin_by_id.verified = True
            existing_admin_by_id.active = True
            admin = existing_admin_by_id
        else:
            admin = Profile(
                id="usr-admin-1",
                email=admin_email,
                role="admin",
                first_name="System",
                last_name="Admin",
                phone="+1-555-0100",
                skills=["System Design", "Python", "Algorithms"],
                onboarded=True,
                verified=True,
                active=True,
            )
            db.add(admin)

    # 2. Default Reviewer
    reviewer = db.query(Profile).filter(Profile.email == "reviewer@example.com").first()
    if not reviewer:
        reviewer = Profile(
            id="usr-reviewer-1",
            email="reviewer@example.com",
            role="reviewer",
            first_name="Jordan",
            last_name="Rivera",
            phone="+1-555-0101",
            skills=["Algorithms", "Python", "JavaScript"],
            onboarded=True,
            verified=True,
            active=True,
        )
        db.add(reviewer)

    # 3. Demo Candidate (with active assigned Top-K challenge)
    demo_cand = db.query(Profile).filter(Profile.email == "candidate@example.com").first()
    if not demo_cand:
        demo_cand = Profile(
            id="usr-candidate-demo",
            email="candidate@example.com",
            role="candidate",
            first_name="Taylor",
            last_name="Brooks",
            phone="+1-555-0199",
            skills=["Python", "Data Structures", "Algorithms"],
            onboarded=True,
            verified=True,
            active=True,
        )
        db.add(demo_cand)

    db.flush()

    # 4. Seed 4 Challenges
    for item in get_seed_challenges():
        existing = db.query(Challenge).filter(Challenge.id == item["id"]).first()
        if not existing:
            db.add(
                Challenge(
                    **item,
                    rubric_weights=RUBRIC_DEFINITION,
                    created_by=admin.id,
                )
            )
    db.flush()

    # Ensure demo candidate has Top-K assignment
    demo_assign = (
        db.query(Assignment)
        .filter(
            Assignment.candidate_id == demo_cand.id,
            Assignment.challenge_id == "chal-top-k-frequent",
        )
        .first()
    )
    if not demo_assign:
        db.add(
            Assignment(
                id="asgn-demo-topk",
                challenge_id="chal-top-k-frequent",
                candidate_id=demo_cand.id,
                assigned_by=admin.id,
                due_date=datetime.now(timezone.utc) + timedelta(days=7),
                status="assigned",
            )
        )

    # 5. Seed 5 synthetic candidates with full sessions, prompts, proctor logs, and scorecards
    synthetic_specs = [
        {
            "id": "usr-syn-1",
            "email": "alex.chen@example.com",
            "first": "Alex",
            "last": "Chen",
            "challenge_id": "chal-top-k-frequent",
            "tokens_used": 2840,
            "debug_tokens": 520,
            "prompt_count": 3,
            "pq": 37.0,
            "pi": 9.0,
            "tc": 30.0,
            "db": 19.0,
            "eff": "Excellent",
            "proctor_flags": 0,
            "duration_min": 14,
            "prompts": [
                ("Implement solve(nums, k) in Python using Counter and deterministic tie-breaking (-freq, value) in O(n log n). Handle k=1 and negative numbers.", 620, 410, 0.8),
                ("Edge case check: ensure duplicate ties sort ascending by value and slice returns exactly k elements.", 410, 380, 1.0),
                ("Bug check: inspect slice [:k-1] in return statement and confirm [:k] restores all k elements.", 520, 500, 1.0),
            ],
            "events": [("session_started", "info", {"fullscreen": True})],
        },
        {
            "id": "usr-syn-2",
            "email": "priya.nair@example.com",
            "first": "Priya",
            "last": "Nair",
            "challenge_id": "chal-top-k-frequent",
            "tokens_used": 10850,
            "debug_tokens": 3950,
            "prompt_count": 6,
            "pq": 24.0,
            "pi": 4.0,
            "tc": 30.0,
            "db": 16.0,
            "eff": "Poor",
            "proctor_flags": 2,
            "duration_min": 27,
            "prompts": [
                ("Solve top k frequent elements.", 1800, 900, 0.2),
                ("Solve top k frequent elements correctly.", 1950, 950, 0.2),
                ("Please solve top k frequent elements with Python.", 1400, 800, 0.6),
                ("Make ties sorted ascending and return list.", 600, 500, 1.0),
                ("Tests failing now, fix everything in the file.", 1100, 850, 0.4),
                ("Check slice boundary [:k] and fix it.", 1000, 1000, 1.0),
            ],
            "events": [
                ("tab_switch", "medium", {"count": 1}),
                ("gaze_away", "low", {"duration_seconds": 6.2}),
            ],
        },
        {
            "id": "usr-syn-3",
            "email": "marcus.reed@example.com",
            "first": "Marcus",
            "last": "Reed",
            "challenge_id": "chal-top-k-frequent",
            "tokens_used": 6400,
            "debug_tokens": 2100,
            "prompt_count": 4,
            "pq": 26.0,
            "pi": 5.0,
            "tc": 24.0,
            "db": 4.0,
            "eff": "Average",
            "proctor_flags": 1,
            "duration_min": 29,
            "prompts": [
                ("Write Python solve(nums, k) using dictionary frequency count.", 900, 700, 0.6),
                ("Sort by frequency descending and value ascending.", 850, 750, 1.0),
                ("Why did tests break after passing?", 1100, 800, 0.2),
                ("Try changing sorting key.", 1200, 950, 0.2),
            ],
            "events": [("paste_detected", "low", {"size": 245, "tab_visible": False})],
        },
        {
            "id": "usr-syn-4",
            "email": "elena.vance@example.com",
            "first": "Elena",
            "last": "Vance",
            "challenge_id": "chal-top-k-frequent",
            "tokens_used": 12000,
            "debug_tokens": 4100,
            "prompt_count": 5,
            "pq": 22.0,
            "pi": 5.0,
            "tc": 27.0,
            "db": 10.0,
            "eff": "Poor",
            "proctor_flags": 3,
            "duration_min": 30,
            "prompts": [
                ("Write solution for top k frequent elements in python with full explanation and tests.", 2100, 1200, 0.4),
                ("Rewrite using heap and also explain time complexity line by line.", 2200, 1400, 0.8),
                ("Fix negative number tie breaking.", 1000, 1000, 1.0),
                ("Debug failing test cases now.", 1500, 1100, 0.4),
                ("Still failing, print intermediate array.", 900, 600, 0.5),
            ],
            "events": [
                ("tab_switch", "medium", {"count": 1}),
                ("other_person", "high", {"confidence": 0.84}),
                ("fullscreen_exit", "medium", {"duration": 4}),
            ],
        },
        {
            "id": "usr-syn-5",
            "email": "sam.okafor@example.com",
            "first": "Sam",
            "last": "Okafor",
            "challenge_id": "chal-two-sum",
            "tokens_used": 3420,
            "debug_tokens": 900,
            "prompt_count": 4,
            "pq": 29.0,
            "pi": 7.0,
            "tc": 27.0,
            "db": 14.0,
            "eff": "Good",
            "proctor_flags": 1,
            "duration_min": 21,
            "prompts": [
                ("Solve Two Sum in Python using a hashmap for O(n) time.", 550, 420, 0.8),
                ("Handle duplicate numbers like [3, 3] without reusing index.", 500, 450, 1.0),
                ("Check return indices after bug injection.", 450, 450, 0.6),
                ("Confirm off-by-one on second index is removed.", 300, 300, 1.0),
            ],
            "events": [("gaze_away", "low", {"duration_seconds": 5.5})],
        },
    ]

    now = datetime.now(timezone.utc)
    for idx, spec in enumerate(synthetic_specs):
        prof = db.query(Profile).filter(Profile.email == spec["email"]).first()
        if not prof:
            prof = Profile(
                id=spec["id"],
                email=spec["email"],
                role="candidate",
                first_name=spec["first"],
                last_name=spec["last"],
                phone=f"+1-555-020{idx}",
                skills=["Python", "Algorithms", "Data Structures"],
                onboarded=True,
                verified=True,
                active=True,
            )
            db.add(prof)
            db.flush()

        sess_id = f"sess-syn-{idx + 1}"
        if db.query(AssessmentSession).filter(AssessmentSession.id == sess_id).first():
            continue

        started = now - timedelta(days=2, hours=idx * 3)
        completed = started + timedelta(minutes=spec["duration_min"])
        assign_id = f"asgn-syn-{idx + 1}"
        db.add(
            Assignment(
                id=assign_id,
                challenge_id=spec["challenge_id"],
                candidate_id=prof.id,
                assigned_by=admin.id,
                due_date=started + timedelta(days=5),
                status="completed",
            )
        )
        db.flush()

        sess = AssessmentSession(
            id=sess_id,
            assignment_id=assign_id,
            candidate_id=prof.id,
            challenge_id=spec["challenge_id"],
            language="python",
            status="completed",
            started_at=started,
            ends_at=started + timedelta(minutes=30),
            completed_at=completed,
            current_code="def solve(nums, k):\n    # Completed session snapshot\n    pass\n",
            context_summary="Candidate implemented frequency map and debugged boundary slice.",
            turns_summarized_count=max(0, spec["prompt_count"] - 2),
            bug_injected=True,
            bug_mutation_id="tk-bug-1",
            pre_bug_code="def solve(nums, k):\n    # Pre-bug accepted code\n    pass\n",
            pre_bug_public_pass_at=started + timedelta(minutes=spec["duration_min"] // 2),
            tokens_used=spec["tokens_used"],
            debug_tokens_used=spec["debug_tokens"],
            prompt_count=spec["prompt_count"],
            recording_chunks=[],
            draft_state={},
        )
        db.add(sess)
        db.flush()

        for t_idx, (prompt_text, p_tok, c_tok, pass_rate) in enumerate(spec["prompts"], start=1):
            db.add(
                PromptTurn(
                    session_id=sess_id,
                    turn_index=t_idx,
                    user_prompt=prompt_text,
                    ai_response="Provided targeted implementation update.",
                    prompt_tokens=p_tok,
                    completion_tokens=c_tok,
                    total_tokens=p_tok + c_tok,
                    estimated_cost=round((p_tok + c_tok) * 0.000002, 6),
                    context_before_tokens=p_tok + 450,
                    context_after_tokens=p_tok + 180,
                    is_debug_phase=t_idx >= len(spec["prompts"]),
                    is_high_consumption=(p_tok + c_tok) > 2200,
                    consumption_reason=(
                        "Prompt requested verbose output beyond solution scope."
                        if (p_tok + c_tok) > 2200
                        else None
                    ),
                    similarity_score=0.91 if idx == 1 and t_idx == 2 else 0.18,
                    pass_rate_after=pass_rate,
                )
            )

        db.add(
            CodeRevision(
                session_id=sess_id,
                revision_number=1,
                code="# Initial revision",
                diff_from_prev="",
                source="editor",
            )
        )
        db.add(
            TestRun(
                session_id=sess_id,
                phase="public",
                passed_count=5,
                total_count=5,
                results=[],
            )
        )
        for ev_idx, (ev_type, sev, details) in enumerate(spec["events"]):
            db.add(
                IntegrityLog(
                    session_id=sess_id,
                    event_type=ev_type,
                    severity=sev,
                    details=details,
                    timestamp_offset_seconds=float((ev_idx + 1) * 120),
                )
            )

        total = round(spec["pq"] + spec["pi"] + spec["tc"] + spec["db"], 1)
        db.add(
            Scorecard(
                session_id=sess_id,
                prompt_quality_score=spec["pq"],
                prompt_quality_reason=(
                    f"Score {spec['pq']}/40. Reason: Evaluated clarity, constraints, edge cases, and algorithmic specificity."
                ),
                prompt_quality_breakdown=[
                    {"criterion": "Clarity of instructions", "score": round(spec["pq"] * 0.14, 1), "max": 5},
                    {"criterion": "Constraints mentioned", "score": round(spec["pq"] * 0.12, 1), "max": 5},
                    {"criterion": "Edge cases considered", "score": round(spec["pq"] * 0.12, 1), "max": 5},
                ],
                prompt_improvement_score=spec["pi"],
                prompt_improvement_reason=(
                    f"Score {spec['pi']}/10. Reason: Measured iterative refinement and repetition ratio across {spec['prompt_count']} prompts."
                ),
                test_cases_score=spec["tc"],
                test_cases_reason=(
                    f"Score {spec['tc']}/30. Reason: Pre-bug public and hidden test execution outcomes."
                ),
                debug_score=spec["db"],
                debug_reason=(
                    f"Score {spec['db']}/20. Reason: Post-injection root cause isolation and fix verification."
                ),
                total_score=total,
                passed=total >= settings.PASS_THRESHOLD,
                token_efficiency_rating=spec["eff"],
                token_efficiency_analysis=(
                    f"Used {spec['tokens_used']} tokens across {spec['prompt_count']} prompts."
                ),
                strengths=["Structured problem breakdown" if spec["pq"] >= 28 else "Completed initial baseline"],
                improvements=["Include explicit edge-case constraints earlier" if spec["pq"] < 35 else "Maintain concise diff requests"],
                personalized_tips=[
                    f"Keep prompts scoped to the failing test rather than restating the problem ({spec['tokens_used']} tokens used).",
                    "Verify slice/loop bounds directly before requesting full rewrites.",
                ],
                overrides={},
            )
        )

    db.commit()
