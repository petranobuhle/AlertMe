-- AlertMe test website: tables for Supabase.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run once.
--
-- Security model
--   * Row level security (RLS) is ON for every table.
--   * The PUBLIC key (role "anon") may only INSERT rows that pass the checks below.
--     It cannot read, change or delete anything, so a copied public key can't download data.
--   * The SECRET key (role "service_role") is used only by the private dashboard, on the server.
--     It bypasses RLS, so it must never be put in the browser or in GitHub.

-- 1. Sign-ins: who is testing ----------------------------------------------------------------
create table public.sign_ins (
    id          uuid primary key default gen_random_uuid(),
    created_at  timestamptz not null default now(),
    session_id  uuid not null,
    tester_key  text not null check (char_length(tester_key) = 16),   -- code from name+district, not the name
    name        text not null check (char_length(name) between 1 and 100),
    role        text not null check (role in ('Small-scale farmer', 'AGRITEX extension officer', 'EMA officer', 'Other')),
    district    text not null check (char_length(district) between 1 and 100),
    consent     boolean not null check (consent = true)               -- no consent, no row
);

-- 2. Visits: one row each time someone opens the website ----------------------------------
create table public.visits (
    id          uuid primary key default gen_random_uuid(),
    created_at  timestamptz not null default now(),
    session_id  uuid not null,
    page        text not null check (page in ('public'))
);

-- 3. Feedback -----------------------------------------------------------------------------------
create table public.feedback (
    id            uuid primary key default gen_random_uuid(),
    created_at    timestamptz not null default now(),
    session_id    uuid not null,
    tester_key    text not null check (char_length(tester_key) = 16),
    role          text not null check (role in ('Small-scale farmer', 'AGRITEX extension officer', 'EMA officer', 'Other')),
    district      text not null check (char_length(district) between 1 and 100),
    week_shown    date not null,
    understood    text not null check (understood in ('Yes', 'Partly', 'No')),
    would_change  text not null check (would_change in ('Yes', 'Maybe', 'No')),
    confusing     text not null default '' check (char_length(confusing) <= 1000),
    rating        smallint not null check (rating between 1 and 5)
);

-- Row level security ON -------------------------------------------------------------------
alter table public.sign_ins enable row level security;
alter table public.visits   enable row level security;
alter table public.feedback enable row level security;

-- The public key may only add rows (no select/update/delete policies = those are refused)
create policy "public can add sign-ins" on public.sign_ins for insert to anon with check (consent = true);
create policy "public can add visits"   on public.visits   for insert to anon with check (true);
create policy "public can add feedback" on public.feedback for insert to anon with check (true);

-- Table permissions, stated explicitly (belt and braces on top of RLS)
revoke all on public.sign_ins, public.visits, public.feedback from anon, authenticated;
grant insert on public.sign_ins, public.visits, public.feedback to anon;
grant select, insert, update, delete on public.sign_ins, public.visits, public.feedback to service_role;

-- Useful for the dashboard's date ordering
create index on public.visits (created_at);
create index on public.sign_ins (created_at);
create index on public.feedback (created_at);
