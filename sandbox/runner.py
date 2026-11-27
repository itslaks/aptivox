import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def run_python_tests(code: str, tests: list[dict], timeout: int = 5) -> list[dict]:
    harness = (
        "import json, sys, time\n"
        f"{code}\n\n"
        "payload = json.loads(sys.stdin.read())\n"
        "results = []\n"
        "for t in payload:\n"
        "    start = time.perf_counter()\n"
        "    try:\n"
        "        actual = solve(*t['args'])\n"
        "        passed = actual == t['expected']\n"
        "        results.append({'id': t['id'], 'name': t['name'], 'passed': passed, 'expected': t['expected'], 'actual': actual, 'error': None, 'duration_ms': round((time.perf_counter()-start)*1000, 2)})\n"
        "    except Exception as exc:\n"
        "        results.append({'id': t['id'], 'name': t['name'], 'passed': False, 'expected': t['expected'], 'actual': None, 'error': f'{type(exc).__name__}: {exc}', 'duration_ms': round((time.perf_counter()-start)*1000, 2)})\n"
        "print(json.dumps(results))\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "sol.py"
        script.write_text(harness, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-I", str(script)],
            input=json.dumps(tests),
            text=True,
            capture_output=True,
            timeout=timeout,
            cwd=tmp,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Execution error").strip()[:500]
            return [
                {
                    "id": t["id"],
                    "name": t["name"],
                    "passed": False,
                    "expected": t["expected"],
                    "actual": None,
                    "error": err,
                    "duration_ms": 0.0,
                }
                for t in tests
            ]
        return json.loads(proc.stdout.strip() or "[]")


def run_js_tests(code: str, tests: list[dict], timeout: int = 5) -> list[dict]:
    harness = (
        f"{code}\n\n"
        "const fs = require('fs');\n"
        "const payload = JSON.parse(fs.readFileSync(0, 'utf-8'));\n"
        "const deepEq = (a, b) => JSON.stringify(a) === JSON.stringify(b);\n"
        "const results = payload.map((t) => {\n"
        "  const start = performance.now();\n"
        "  try {\n"
        "    const actual = solve(...t.args);\n"
        "    return { id: t.id, name: t.name, passed: deepEq(actual, t.expected), expected: t.expected, actual, error: null, duration_ms: Number((performance.now()-start).toFixed(2)) };\n"
        "  } catch (err) {\n"
        "    return { id: t.id, name: t.name, passed: false, expected: t.expected, actual: null, error: String(err), duration_ms: Number((performance.now()-start).toFixed(2)) };\n"
        "  }\n"
        "});\n"
        "process.stdout.write(JSON.stringify(results));\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "sol.js"
        script.write_text(harness, encoding="utf-8")
        proc = subprocess.run(
            ["node", str(script)],
            input=json.dumps(tests),
            text=True,
            capture_output=True,
            timeout=timeout,
            cwd=tmp,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "Execution error").strip()[:500]
            return [
                {
                    "id": t["id"],
                    "name": t["name"],
                    "passed": False,
                    "expected": t["expected"],
                    "actual": None,
                    "error": err,
                    "duration_ms": 0.0,
                }
                for t in tests
            ]
        return json.loads(proc.stdout.strip() or "[]")


if __name__ == "__main__":
    req = json.loads(sys.stdin.read())
    lang = req.get("language", "python").lower()
    code = req.get("code", "")
    tests = req.get("tests", [])
    timeout = int(req.get("timeout", 5))
    try:
        if lang == "javascript":
            out = run_js_tests(code, tests, timeout)
        else:
            out = run_python_tests(code, tests, timeout)
        print(json.dumps({"results": out}))
    except subprocess.TimeoutExpired:
        print(
            json.dumps(
                {
                    "results": [
                        {
                            "id": t["id"],
                            "name": t["name"],
                            "passed": False,
                            "expected": t["expected"],
                            "actual": None,
                            "error": f"TimeLimitExceeded ({timeout}s)",
                            "duration_ms": timeout * 1000.0,
                        }
                        for t in tests
                    ]
                }
            )
        )
