import json
import logging
import subprocess
import sys
import tempfile
from pathlib import Path
import httpx
from app.config import get_settings

logger = logging.getLogger("skilltest.sandbox")

SANDBOX_RUNNER_PATH = Path(__file__).resolve().parents[3] / "sandbox" / "runner.py"


def _timeout_results(tests: list[dict], timeout: int, error_msg: str) -> list[dict]:
    return [
        {
            "id": t["id"],
            "name": t["name"],
            "passed": False,
            "expected": t["expected"],
            "actual": None,
            "error": error_msg,
            "duration_ms": float(timeout * 1000),
        }
        for t in tests
    ]


def _run_subprocess(language: str, code: str, tests: list[dict], timeout: int) -> list[dict]:
    payload = json.dumps(
        {"language": language, "code": code, "tests": tests, "timeout": timeout}
    )
    if SANDBOX_RUNNER_PATH.exists():
        proc = subprocess.run(
            [sys.executable, str(SANDBOX_RUNNER_PATH)],
            input=payload,
            text=True,
            capture_output=True,
            timeout=timeout + 2,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return json.loads(proc.stdout.strip()).get("results", [])
        err = (proc.stderr or proc.stdout or "Sandbox execution failed").strip()[:400]
        return _timeout_results(tests, timeout, err)

    # Inline fallback if runner.py not bundled (e.g. serverless backend root)
    if language == "python":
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
            if proc.returncode == 0 and proc.stdout.strip():
                return json.loads(proc.stdout.strip())
            err = (proc.stderr or proc.stdout or "Execution error").strip()[:400]
            return _timeout_results(tests, timeout, err)
    return _timeout_results(tests, timeout, "JavaScript runner unavailable in Python-only serverless mode; set SANDBOX_MODE=piston or judge0.")


def _run_docker(language: str, code: str, tests: list[dict], timeout: int) -> list[dict]:
    settings = get_settings()
    payload = json.dumps(
        {"language": language, "code": code, "tests": tests, "timeout": timeout}
    )
    cmd = [
        "docker",
        "run",
        "--rm",
        "-i",
        "--network=none",
        f"--cpus={settings.SANDBOX_CPU_LIMIT}",
        f"--memory={settings.SANDBOX_MEMORY_MB}m",
        "--pids-limit=64",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=64m",
        settings.SANDBOX_IMAGE,
    ]
    proc = subprocess.run(
        cmd,
        input=payload,
        text=True,
        capture_output=True,
        timeout=timeout + 5,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return json.loads(proc.stdout.strip()).get("results", [])
    err = (proc.stderr or proc.stdout or "Docker sandbox error").strip()[:400]
    return _timeout_results(tests, timeout, err)


def _run_piston(language: str, code: str, tests: list[dict], timeout: int) -> list[dict]:
    settings = get_settings()
    if language == "python":
        harness = (
            "import json, sys\n"
            f"{code}\n"
            f"tests = {json.dumps(tests)}\n"
            "res = []\n"
            "for t in tests:\n"
            "    try:\n"
            "        a = solve(*t['args'])\n"
            "        res.append({'id': t['id'], 'name': t['name'], 'passed': a == t['expected'], 'expected': t['expected'], 'actual': a, 'error': None, 'duration_ms': 1.0})\n"
            "    except Exception as e:\n"
            "        res.append({'id': t['id'], 'name': t['name'], 'passed': False, 'expected': t['expected'], 'actual': None, 'error': str(e), 'duration_ms': 1.0})\n"
            "print(json.dumps(res))\n"
        )
        lang_cfg = {"language": "python", "version": "3.10.0", "files": [{"content": harness}]}
    else:
        harness = (
            f"{code}\n"
            f"const tests = {json.dumps(tests)};\n"
            "const res = tests.map(t => { try { const a = solve(...t.args); return { id: t.id, name: t.name, passed: JSON.stringify(a) === JSON.stringify(t.expected), expected: t.expected, actual: a, error: null, duration_ms: 1.0 }; } catch (e) { return { id: t.id, name: t.name, passed: false, expected: t.expected, actual: null, error: String(e), duration_ms: 1.0 }; } });\n"
            "console.log(JSON.stringify(res));\n"
        )
        lang_cfg = {"language": "javascript", "version": "18.15.0", "files": [{"content": harness}]}

    resp = httpx.post(settings.PISTON_URL, json=lang_cfg, timeout=timeout + 5)
    resp.raise_for_status()
    run = resp.json().get("run", {})
    stdout = (run.get("stdout") or "").strip()
    if stdout:
        return json.loads(stdout)
    return _timeout_results(tests, timeout, (run.get("stderr") or "Piston error")[:400])


def _run_judge0(language: str, code: str, tests: list[dict], timeout: int) -> list[dict]:
    settings = get_settings()
    if not settings.JUDGE0_URL:
        return _run_subprocess(language, code, tests, timeout)
    lang_id = 71 if language == "python" else 63
    harness = (
        f"{code}\nimport json\ntests={json.dumps(tests)}\n"
        "print(json.dumps([{'id':t['id'],'name':t['name'],'passed':solve(*t['args'])==t['expected'],'expected':t['expected'],'actual':solve(*t['args']),'error':None,'duration_ms':1.0} for t in tests]))\n"
        if language == "python"
        else f"{code}\nconst tests={json.dumps(tests)};console.log(JSON.stringify(tests.map(t=>{{const a=solve(...t.args);return {{id:t.id,name:t.name,passed:JSON.stringify(a)===JSON.stringify(t.expected),expected:t.expected,actual:a,error:null,duration_ms:1.0}};}})));"
    )
    headers = {"X-Auth-Token": settings.JUDGE0_API_KEY} if settings.JUDGE0_API_KEY else {}
    resp = httpx.post(
        f"{settings.JUDGE0_URL.rstrip('/')}/submissions?base64_encoded=false&wait=true",
        json={"source_code": harness, "language_id": lang_id},
        headers=headers,
        timeout=timeout + 8,
    )
    resp.raise_for_status()
    out = (resp.json().get("stdout") or "").strip()
    if out:
        return json.loads(out)
    return _timeout_results(tests, timeout, (resp.json().get("stderr") or "Judge0 error")[:400])


def execute_tests(code: str, language: str, tests: list[dict]) -> dict:
    settings = get_settings()
    mode = settings.SANDBOX_MODE.strip().lower()
    timeout = settings.SANDBOX_TIMEOUT_SECONDS
    lang = language.strip().lower()

    try:
        if mode == "docker":
            try:
                results = _run_docker(lang, code, tests, timeout)
            except Exception as exc:
                logger.warning("Docker unavailable (%s); falling back to subprocess sandbox.", exc)
                results = _run_subprocess(lang, code, tests, timeout)
        elif mode == "piston":
            results = _run_piston(lang, code, tests, timeout)
        elif mode == "judge0":
            results = _run_judge0(lang, code, tests, timeout)
        else:
            results = _run_subprocess(lang, code, tests, timeout)
    except subprocess.TimeoutExpired:
        results = _timeout_results(tests, timeout, f"TimeLimitExceeded ({timeout}s)")
    except Exception as exc:
        results = _timeout_results(tests, timeout, str(exc)[:400])

    passed_count = sum(1 for r in results if r.get("passed"))
    total_count = len(tests)
    pass_rate = round(passed_count / max(1, total_count), 3)
    return {
        "passed_count": passed_count,
        "total_count": total_count,
        "pass_rate": pass_rate,
        "results": results,
    }
