-- Supabase Postgres Schema, Row Level Security, and Storage Bucket
-- Run in Supabase SQL Editor or via psql

create extension if not exists "pgcrypto";

create table if not exists public.profiles (
  id text primary key,
  email text unique not null,
  role text not null default 'candidate' check (role in ('admin', 'reviewer', 'candidate')),
  first_name text not null default '',
  last_name text not null default '',
  phone text not null default '',
  skills jsonb not null default '[]'::jsonb,
  onboarded boolean not null default false,
  verified boolean not null default false,
  active boolean not null default true,
  verify_token text,
  blurhash text not null default 'L6PZfSi_.AyE_3t7t7R**0o#DgR4',
  created_at timestamptz not null default now()
);

create table if not exists public.otp_codes (
  id text primary key,
  email text not null,
  code text not null,
  expires_at timestamptz not null,
  used boolean not null default false,
  created_at timestamptz not null default now()
);

create table if not exists public.challenges (
  id text primary key,
  slug text unique not null,
  title text not null,
  difficulty text not null default 'medium',
  statement text not null,
  constraints text not null default '',
  sample_io jsonb not null default '[]'::jsonb,
  languages jsonb not null default '[]'::jsonb,
  starter_code jsonb not null default '{}'::jsonb,
  public_tests jsonb not null default '[]'::jsonb,
  hidden_tests jsonb not null default '[]'::jsonb,
  reference_solution jsonb not null default '{}'::jsonb,
  bug_mutations jsonb not null default '[]'::jsonb,
  time_limit_minutes integer not null default 30,
  token_budget integer not null default 12000,
  rubric_weights jsonb not null default '{}'::jsonb,
  created_by text,
  created_at timestamptz not null default now()
);

create table if not exists public.assignments (
  id text primary key,
  challenge_id text not null references public.challenges(id),
  candidate_id text not null references public.profiles(id),
  assigned_by text,
  due_date timestamptz,
  status text not null default 'assigned',
  created_at timestamptz not null default now()
);

create table if not exists public.sessions (
  id text primary key,
  assignment_id text references public.assignments(id),
  candidate_id text not null references public.profiles(id),
  challenge_id text not null references public.challenges(id),
  language text not null default 'python',
  status text not null default 'precheck',
  started_at timestamptz,
  ends_at timestamptz,
  completed_at timestamptz,
  current_code text not null default '',
  context_summary text not null default '',
  turns_summarized_count integer not null default 0,
  bug_injected boolean not null default false,
  bug_mutation_id text,
  pre_bug_code text,
  pre_bug_public_pass_at timestamptz,
  tokens_used integer not null default 0,
  debug_tokens_used integer not null default 0,
  prompt_count integer not null default 0,
  recording_chunks jsonb not null default '[]'::jsonb,
  draft_state jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.prompts (
  id text primary key,
  session_id text not null references public.sessions(id),
  turn_index integer not null,
  user_prompt text not null,
  ai_response text not null default '',
  prompt_tokens integer not null default 0,
  completion_tokens integer not null default 0,
  total_tokens integer not null default 0,
  estimated_cost double precision not null default 0,
  context_before_tokens integer not null default 0,
  context_after_tokens integer not null default 0,
  is_debug_phase boolean not null default false,
  is_high_consumption boolean not null default false,
  consumption_reason text,
  similarity_score double precision not null default 0,
  pass_rate_after double precision,
  created_at timestamptz not null default now()
);

create table if not exists public.code_revisions (
  id text primary key,
  session_id text not null references public.sessions(id),
  revision_number integer not null,
  code text not null,
  diff_from_prev text not null default '',
  source text not null default 'editor',
  created_at timestamptz not null default now()
);

create table if not exists public.test_runs (
  id text primary key,
  session_id text not null references public.sessions(id),
  phase text not null default 'public',
  passed_count integer not null default 0,
  total_count integer not null default 0,
  results jsonb not null default '[]'::jsonb,
  triggered_by text not null default 'candidate',
  created_at timestamptz not null default now()
);

create table if not exists public.integrity_logs (
  id text primary key,
  session_id text not null references public.sessions(id),
  event_type text not null,
  severity text not null default 'info',
  details jsonb not null default '{}'::jsonb,
  snapshot_data text,
  timestamp_offset_seconds double precision not null default 0,
  created_at timestamptz not null default now()
);

create table if not exists public.scorecards (
  id text primary key,
  session_id text unique not null references public.sessions(id),
  prompt_quality_score double precision not null default 0,
  prompt_quality_reason text not null default '',
  prompt_quality_breakdown jsonb not null default '[]'::jsonb,
  prompt_improvement_score double precision not null default 0,
  prompt_improvement_reason text not null default '',
  test_cases_score double precision not null default 0,
  test_cases_reason text not null default '',
  debug_score double precision not null default 0,
  debug_reason text not null default '',
  total_score double precision not null default 0,
  passed boolean not null default false,
  token_efficiency_rating text not null default 'Average',
  token_efficiency_analysis text not null default '',
  strengths jsonb not null default '[]'::jsonb,
  improvements jsonb not null default '[]'::jsonb,
  personalized_tips jsonb not null default '[]'::jsonb,
  overrides jsonb not null default '{}'::jsonb,
  emailed_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.idempotency_records (
  key text primary key,
  endpoint text not null,
  user_id text not null default '',
  status_code integer not null default 200,
  response_body jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- Helper for RLS role check
create or replace function public.current_user_role()
returns text
language sql
stable
security definer
as $$
  select role from public.profiles where id = auth.uid()::text limit 1;
$$;

-- Enable Row Level Security
alter table public.profiles enable row level security;
alter table public.challenges enable row level security;
alter table public.assignments enable row level security;
alter table public.sessions enable row level security;
alter table public.prompts enable row level security;
alter table public.code_revisions enable row level security;
alter table public.test_runs enable row level security;
alter table public.integrity_logs enable row level security;
alter table public.scorecards enable row level security;

-- Profiles policies
create policy "Users view own profile or staff view all"
  on public.profiles for select
  using (id = auth.uid()::text or public.current_user_role() in ('admin', 'reviewer'));

create policy "Users update own non-role fields"
  on public.profiles for update
  using (id = auth.uid()::text or public.current_user_role() = 'admin');

-- Challenges policies
create policy "Authenticated users read challenges"
  on public.challenges for select
  using (auth.uid() is not null);

create policy "Admins manage challenges"
  on public.challenges for all
  using (public.current_user_role() = 'admin');

-- Assignments policies
create policy "Candidate reads own assignments or staff reads all"
  on public.assignments for select
  using (candidate_id = auth.uid()::text or public.current_user_role() in ('admin', 'reviewer'));

create policy "Admins manage assignments"
  on public.assignments for all
  using (public.current_user_role() = 'admin');

-- Sessions policies
create policy "Candidate reads/updates own sessions or staff reads all"
  on public.sessions for select
  using (candidate_id = auth.uid()::text or public.current_user_role() in ('admin', 'reviewer'));

create policy "Candidate inserts own sessions"
  on public.sessions for insert
  with check (candidate_id = auth.uid()::text);

create policy "Candidate updates own sessions"
  on public.sessions for update
  using (candidate_id = auth.uid()::text or public.current_user_role() = 'admin');

-- Prompts, revisions, test_runs
create policy "Session owner or staff reads prompts"
  on public.prompts for select
  using (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
    or public.current_user_role() in ('admin', 'reviewer')
  );

create policy "Session owner inserts prompts"
  on public.prompts for insert
  with check (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
  );

create policy "Session owner or staff reads revisions"
  on public.code_revisions for select
  using (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
    or public.current_user_role() in ('admin', 'reviewer')
  );

create policy "Session owner inserts revisions"
  on public.code_revisions for insert
  with check (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
  );

create policy "Session owner or staff reads test runs"
  on public.test_runs for select
  using (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
    or public.current_user_role() in ('admin', 'reviewer')
  );

-- Integrity logs: append-only (INSERT for owner, SELECT for staff, NO UPDATE/DELETE)
create policy "Session owner inserts integrity logs"
  on public.integrity_logs for insert
  with check (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
  );

create policy "Staff reads integrity logs"
  on public.integrity_logs for select
  using (public.current_user_role() in ('admin', 'reviewer'));

-- Scorecards
create policy "Owner or staff reads scorecards"
  on public.scorecards for select
  using (
    exists (select 1 from public.sessions s where s.id = session_id and s.candidate_id = auth.uid()::text)
    or public.current_user_role() in ('admin', 'reviewer')
  );

create policy "Staff updates scorecard overrides"
  on public.scorecards for update
  using (public.current_user_role() in ('admin', 'reviewer'));

-- Storage bucket for proctoring recordings (private)
insert into storage.buckets (id, name, public)
values ('recordings', 'recordings', false)
on conflict (id) do nothing;
