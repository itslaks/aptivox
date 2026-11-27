# Installation and Launch Instructions

This guide covers where to obtain every required key or service, how to install dependencies, and how to run and open the SkillTest platform.

---

## 1. Prerequisites (What to Install)

### Option A: Docker Compose (Recommended for full stack + Docker code sandbox)
- **Docker Desktop** (includes Docker Engine and Docker Compose): https://www.docker.com/products/docker-desktop/

### Option B: Local Run (Without Docker, e.g., Windows/macOS dev)
- **Node.js 20+** (includes `npm`): https://nodejs.org/
- **Python 3.12+** (includes `pip`): https://www.python.org/downloads/
- **Git** (optional, for cloning): https://git-scm.com/downloads

---

## 2. Where to Get Required Keys & Services (All Free Tiers)

You can run a **local offline demo immediately** with zero external accounts by keeping `DEV_OTP_BYPASS=true`, `DATABASE_URL=sqlite:///./skilltest_dev.db`, and `SANDBOX_MODE=subprocess` in `.env` (see Section 3).

When you are ready to connect external cloud services, here is where to get each free credential:

### A. Supabase (Auth, Postgres Database, Private Video Storage)
1. Go to https://supabase.com and create a free project.
2. In your Supabase Dashboard, go to **Project Settings -> API** to copy:
   - `SUPABASE_URL` (Project URL)
   - `SUPABASE_ANON_KEY` (`anon` public key)
   - `SUPABASE_SERVICE_ROLE_KEY` (`service_role` secret key)
3. Go to **Project Settings -> Database -> Connection string (URI)** to copy:
   - `DATABASE_URL` (use the Postgres URI; replace `[YOUR-PASSWORD]` with your database password).
4. Open **SQL Editor** in Supabase, paste the contents of `supabase/migrations/001_initial_schema.sql`, and click **Run**. This creates all tables, enables Row Level Security (RLS), and creates the private `recordings` storage bucket.

### B. LLM API Keys (Gemini or OpenAI)
The platform uses separate keys for candidate chat (`CANDIDATE_AI_API_KEY`) and admin/reviewer judging & tips (`ADMIN_REVIEWER_AI_API_KEY`). You can use the same key for both or separate keys.
- **Google Gemini (Default, Free Tier available)**:
  1. Go to Google AI Studio: https://aistudio.google.com/apikey
  2. Click **Create API key** and copy it into `CANDIDATE_AI_API_KEY` and `ADMIN_REVIEWER_AI_API_KEY`.
  3. Set `LLM_PROVIDER=gemini`, `CANDIDATE_AI_MODEL=gemini-2.5-flash`, `ADMIN_REVIEWER_AI_MODEL=gemini-2.5-flash`, `JUDGE_MODEL=gemini-2.5-flash`.
- **OpenAI (Alternate)**:
  1. Go to https://platform.openai.com/api-keys and create a secret key.
  2. Set `LLM_PROVIDER=openai` and set `CANDIDATE_AI_MODEL`, `ADMIN_REVIEWER_AI_MODEL`, and `JUDGE_MODEL` (for example `gpt-4o-mini`).

*(Note: If you leave the AI API keys blank during local testing, the backend automatically uses its built-in deterministic fallback assistant so all workflows still run.)*

### C. Custom SMTP Email (For OTP Login, Verification Links & Report Emails)
Supabase's default mailer has a strict hourly limit. Pick any free SMTP provider:
1. **Brevo (Free tier: 300 emails/day)** — https://www.brevo.com/
   - Go to **SMTP & API -> SMTP** to get your SMTP login and key.
   - `SMTP_HOST=smtp-relay.brevo.com`
   - `SMTP_PORT=587`
   - `SMTP_USER=<your Brevo SMTP login>`
   - `SMTP_PASS=<your Brevo SMTP key>`
   - `SMTP_FROM=<your verified sender email>`
2. **Resend (Free tier)** — https://resend.com/
   - `SMTP_HOST=smtp.resend.com`
   - `SMTP_PORT=587`
   - `SMTP_USER=resend`
   - `SMTP_PASS=<your Resend API key>`
   - `SMTP_FROM=<your verified sender email>`
3. **Gmail App Password (Free for personal testing)** — https://myaccount.google.com/apppasswords
   - Enable 2-Step Verification on your Google account, then create a 16-character App Password.
   - `SMTP_HOST=smtp.gmail.com`
   - `SMTP_PORT=587`
   - `SMTP_USER=<your@gmail.com>`
   - `SMTP_PASS=<16-char app password>`
   - `SMTP_FROM=<your@gmail.com>`

Also enter these same SMTP credentials under **Supabase Dashboard -> Authentication -> SMTP Settings** when using Supabase Auth in production.

---

## 3. Configure `.env`

1. In the project root (`skilltest/`), copy `.env.example` to `.env`:
   - **Windows PowerShell**:
     ```powershell
     Copy-Item .env.example .env
     ```
   - **macOS / Linux**:
     ```bash
     cp .env.example .env
     ```
2. Open `.env` and review these key settings:
   - `ADMIN_EMAIL=admin@example.com` (the seeded admin email)
   - `DEV_OTP_BYPASS=true` (prints 6-digit OTPs and verification links to the backend terminal for quick local demos; set `false` in production)
   - `SANDBOX_MODE=docker` (use `docker` with Docker Compose, or `subprocess` if running locally without Docker Desktop)
   - `JWT_SECRET=<any-long-random-string>` (change for production)

---

## 4. How to Install and Run

### Method 1: Using Docker Compose (All Services)
From the `skilltest/` root directory:
```bash
docker compose up --build
```
This builds the isolated `skilltest-sandbox:latest` runner image, starts the FastAPI backend (and runs Alembic migrations + database seeding automatically), and starts the Next.js frontend.

### Method 2: Running Locally Without Docker (Windows PowerShell / Terminal)

1. Ensure `.env` has:
   ```env
   DATABASE_URL=sqlite:///./skilltest_dev.db
   SANDBOX_MODE=subprocess
   DEV_OTP_BYPASS=true
   ```
2. **Terminal 1 — Install & Start Backend**:
   ```powershell
   cd backend
   python -m pip install -r requirements.txt
   python -m alembic upgrade head
   python -m uvicorn app.main:app --reload --port 8000
   ```
3. **Terminal 2 — Install & Start Frontend**:
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

---

## 5. How to Open and Log In

Once both servers are running, open your browser to:
- **App URL**: http://localhost:3000 (redirects to `/login`)
- **Backend Health / API Docs**: http://localhost:8000/docs

### Seeded Accounts (Ready Out of the Box)
With `DEV_OTP_BYPASS=true`, enter any seeded email on `/login`, click **Send code**, and copy the 6-digit OTP printed in the **Backend Terminal**:

| Role | Email | What It Shows |
|---|---|---|
| **Admin** | `admin@example.com` (or your `ADMIN_EMAIL` in `.env`) | Create reviewers, create challenges, bulk-assign tests, view `.env` settings |
| **Reviewer** | `reviewer@example.com` | View 5 seeded synthetic candidates, scatter chart, proctor logs, score overrides, Excel export |
| **Candidate** | `candidate@example.com` | Pre-assigned **Top-K Frequent Elements** test ready to launch via **Start Test** |

### Self-Registering a New Candidate
1. On `/login`, click **No account? Create account** (`/register`).
2. Fill in First Name, Last Name, Email, and Phone Number, then click **Register**.
3. Open the verification link from your email inbox (or copy the `[DEV_OTP_BYPASS] Verification link` printed in the Backend Terminal and open it in the browser).
4. Return to `/login`, request your 6-digit OTP, verify it on `/verify`, and complete the one-time skillset onboarding screen (`/onboarding`).
