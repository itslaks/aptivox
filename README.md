# SkillTest: AI-Assisted Coding Assessment Platform

SkillTest evaluates how developers prompt, reason, optimize token spend, and debug alongside an AI coding assistant. Candidates work inside an isolated execution environment, pass public tests, receive a deterministic bug injection, isolate and fix the regression, and receive an explainable 100-point scorecard.

## Quick Start

1. Copy `.env.example` to `.env` and fill in your keys:
   ```bash
   cp .env.example .env
   ```
2. Start the full stack with Docker Compose:
   ```bash
   docker compose up --build
   ```
   - Frontend: `http://localhost:3000`
   - Backend API & OpenAPI docs: `http://localhost:8000/docs`

### Local Development (without Docker)

- **Backend**:
  ```bash
  cd backend
  pip install -r requirements.txt
  alembic upgrade head
  uvicorn app.main:app --reload --port 8000
  ```
- **Frontend**:
  ```bash
  cd frontend
  npm install
  npm run dev
  ```

Note: When running locally on Windows or CI without a Docker daemon, set `SANDBOX_MODE=subprocess` in `.env`. In Docker Compose, `SANDBOX_MODE=docker` executes code inside `skilltest-sandbox:latest` with `--network=none`, CPU, memory, and PID limits.

## Supabase Setup

1. Create a free Supabase project and copy `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, and `DATABASE_URL` (Postgres connection string) into `.env`.
2. Open the Supabase SQL Editor and run `supabase/migrations/001_initial_schema.sql`. This creates all tables, enables Row Level Security (RLS), configures append-only `integrity_logs` policies, and creates the private `recordings` storage bucket.
3. **Custom SMTP (Required for production OTP & report emails)**:
   Supabase's built-in emailer has a strict hourly limit. Configure a free SMTP provider in `.env` (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM`) and in Supabase Auth -> SMTP Settings:
   - **Brevo (free tier, 300 emails/day)**: `smtp-relay.brevo.com`, port `587`, SMTP login & key.
   - **Resend (free tier)**: `smtp.resend.com`, port `587`, user `resend`, password `<API_KEY>`.
   - **Gmail App Password**: `smtp.gmail.com`, port `587`, Gmail address + 16-character App Password.
   - For offline or local demos without SMTP, set `DEV_OTP_BYPASS=true` in `.env` so verification links and 6-digit OTP codes print directly to the backend console.

## Environment Variable Reference

| Variable | Description | Default |
|---|---|---|
| `ADMIN_EMAIL` | Pre-seeded admin account email | `admin@example.com` |
| `LLM_PROVIDER` | `gemini` or `openai` | `gemini` |
| `CANDIDATE_AI_API_KEY` | API key for candidate assistant | empty |
| `CANDIDATE_AI_MODEL` | Model for candidate assistant | `gemini-2.5-flash` |
| `ADMIN_REVIEWER_AI_API_KEY` | API key for judging & report tips | empty |
| `JUDGE_MODEL` | Model for rubric judging & tips | `gemini-2.5-flash` |
| `SANDBOX_MODE` | `docker`, `piston`, `judge0`, or `subprocess` | `docker` |
| `AI_HOTKEY` | Shortcut to open/focus AI chat | `Ctrl+Shift+L` |
| `IDLE_PROMPT_SECONDS` | Idle delay before helper popup | `120` |
| `GAZE_AWAY_SECONDS` | Gaze-away duration before logging | `5` |
| `PROCTOR_SENSITIVITY` | `low`, `medium`, or `high` | `medium` |
| `PROCTOR_CONFIRM_FRAMES` | Frames required before logging | `5` |
| `CONTEXT_SUMMARIZE_AFTER_TURNS` | Turns before context summarization | `4` |
| `TOKEN_AMBER_PERCENT` / `TOKEN_RED_PERCENT` | Meter warning thresholds | `70` / `90` |
| `HIGH_CONSUMPTION_MULTIPLIER` | Multiplier over running average | `2` |
| `SIMILARITY_THRESHOLD` | Duplicate prompt detection cutoff | `0.85` |
| `DEBUG_TOKEN_PENALTY_PERCENT` | Debug token budget penalty cutoff | `30` |
| `PASS_THRESHOLD` | Passing score out of 100 | `60` |

### Note on AI Hotkey (`Ctrl+Shift+L` vs `Windows+L`)

Browsers cannot intercept `Windows+L` because the operating system reserves it at the kernel level to lock the workstation. The default `AI_HOTKEY` is `Ctrl+Shift+L` (and automatically binds `Cmd+Shift+L` on macOS).

## 7-Minute Demo Script

1. **Admin Login via OTP**: Open `/login`, enter `ADMIN_EMAIL` (`admin@example.com`), retrieve the 6-digit OTP from email or server console (`DEV_OTP_BYPASS=true`), and verify on `/verify` to land on `/admin`.
2. **Create Reviewer & Assign Test**: On `/admin`, create a reviewer (receives verification link) and assign **Top-K Frequent Elements** (Python, 5 public + 5 hidden tests, 30 min, 12,000 tokens) to `candidate@example.com`.
3. **Candidate Onboarding & Device Checks**: Sign in as a newly registered candidate (complete skill onboarding) or `candidate@example.com`. Click **Start Test**, accept consent, pass camera/mic permission, 3s microphone signal check, and single-person plain-background check, then enter fullscreen.
4. **Vague Prompt & Wasteful Warning**: Send `"Solve top k"` to observe low prompt specificity, then paste the problem statement into the chat box to observe the pre-send high-consumption warning (`You re-pasted the problem statement...`) and efficiency hint.
5. **Refined Prompt & Context Reduction**: Send targeted prompts specifying `Counter`, `(-freq, val)` tie-breaking, and `O(n log n)` constraints; after 4 turns, inspect the `"Context reduced from A to B tokens"` banner and the live segmented token meter.
6. **Public Pass -> Bug Injection -> Debug**: Run public tests until 5/5 pass. Observe the inline red notice bar `"A bug has been introduced. Find and fix it."` as tests immediately fail on the injected `[:k - 1]` slice bug. Use the AI (or Diff View) to isolate and fix the bug, then re-run to confirm 5/5 pass.
7. **Submit, Instant Report & Email**: Click **Submit** to trigger hidden test execution on both pre-bug and debugged code, view the instant explainable 40/10/30/20 scorecard + personalized AI tips, and verify the SMTP email delivery.
8. **Reviewer Dashboard, Proctoring Sensitivity & Excel Export**: Sign in as reviewer (`reviewer@example.com`), inspect the 5 synthetic candidates + the new session, view the scatter plot and recording timeline with proctor events (change `PROCTOR_SENSITIVITY=high` in `.env` to demonstrate stricter detection), override a component score with a written reason, and click **Export Excel** to download the `.xlsx` report.
