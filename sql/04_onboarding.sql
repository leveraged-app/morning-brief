-- Leveraged onboarding: remembers where someone is in the set-up questions, that they are 16+ and accepted the Terms,
-- and makes their profile. It also copies the XP and streak from their phone, once.
-- Safe to run more than once. It never changes the XP, streak, clubs or settings of anyone who already has a profile.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- If anything fails, nothing is changed. Run 01 and 03 before this, and 02_security_audit.sql after it.
--
-- How it stays safe: the new table has row-level security on and no direct access at all. The pages can only use the
-- three functions below. Each one checks who is calling and only ever touches that person's own row.

begin;

-- 1. Stop now, changing nothing, if the tables aren't what this file expects
do $$
declare v text;
begin
  select string_agg(x.tbl || '.' || x.col, ', ') into v
  from (values ('profiles','display_name'),('profiles','username'),('profiles','school'),('profiles','track'),('profiles','level'),
               ('profiles','xp_total'),('profiles','streak'),('profiles','best_streak'),('profiles','last_active'),('profiles','freezes'),
               ('clubs','name'),('clubs','code')) x(tbl, col)
  where not exists (select 1 from information_schema.columns c
                    where c.table_schema = 'public' and c.table_name = x.tbl and c.column_name = x.col);
  if v is not null then raise exception 'Missing: %. Send this message to Claude Code.', v; end if;
  if to_regprocedure('public.lev_limit(uuid, text, integer)') is null then raise exception 'Run sql/03_network.sql first.'; end if;
end $$;

-- 2. School is optional now
alter table public.profiles alter column school drop not null;

-- 3. One row per new person. Deleted with their account
create table if not exists public.onboarding (
  user_id uuid primary key references auth.users (id) on delete cascade,
  step text not null default 'track' constraint lev_ob_step check (step in ('name','track','level','goal','school','club','done')),
  name text constraint lev_ob_name check (char_length(name) <= 40),   -- only until the profile exists
  terms text constraint lev_ob_terms check (terms ~ '^\d{4}-\d{2}-\d{2}$'),   -- which Terms they accepted, with "I'm 16 or older"
  terms_at timestamptz,
  aim text constraint lev_ob_aim check (aim in ('ib','pe','st','consulting','accounting','er')),
  level text constraint lev_ob_level check (level in ('intern','analyst','partner')),
  goal smallint constraint lev_ob_goal check (goal in (30, 60, 120, 200)),
  created_at timestamptz not null default now(),
  done_at timestamptz
);
alter table public.onboarding enable row level security;
revoke all on public.onboarding from public, anon, authenticated;

-- Deleting a profile removes this too
create or replace function public.lev_on_profile_gone() returns trigger
language plpgsql security definer set search_path = '' as $$
begin delete from public.onboarding where user_id = old.id; return null; end $$;
drop trigger if exists lev_profile_gone on public.profiles;
create trigger lev_profile_gone after delete on public.profiles for each row execute function public.lev_on_profile_gone();

-- 4. Where the signed-in person is. "new" is true while they still have questions to answer
create or replace function public.onboarding_state() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare v_me uuid := auth.uid(); o public.onboarding; p public.profiles;
begin
  if v_me is null then raise exception 'Sign in to do that.' using errcode = '42501'; end if;
  select * into o from public.onboarding where user_id = v_me;
  select * into p from public.profiles where id = v_me;
  return jsonb_build_object(
    'new', case when p.id is null then true else o.user_id is not null and o.done_at is null end,   -- a profile and no row = joined before this existed
    'step', o.step, 'terms', o.terms, 'name', coalesce(p.display_name, o.name), 'aim', o.aim,
    'level', coalesce(p.level, o.level), 'goal', o.goal, 'track', p.track, 'school', p.school);
end $$;

-- 5. Save answers. Anything left out stays as it was. The profile is made as soon as the name, the Terms, the track, the
--    level and the goal are all there, and never without the Terms. p_phone is {xp, streak, best, last, freezes} from the
--    phone. It counts only at that moment, so it can't be added twice, and it stays out of the leagues.
create or replace function public.save_onboarding(p_step text default null, p_name text default null, p_terms text default null,
  p_aim text default null, p_level text default null, p_goal integer default null, p_school text default null, p_phone jsonb default null)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_me uuid := auth.uid(); o public.onboarding; v_base text; v_user text; v_con text; v_track text; v_last date; v_days integer; v_streak integer; i integer := 0;
  v_today date := (now() at time zone 'America/Toronto')::date;
begin
  if v_me is null then raise exception 'Sign in to do that.' using errcode = '42501'; end if;
  perform pg_advisory_xact_lock(hashtextextended('lev-onboarding' || v_me::text, 0));   -- two tabs at once take turns
  -- People who joined before this existed, or who have finished, have nothing to save here
  if not exists (select 1 from public.onboarding where user_id = v_me and done_at is null)
     and exists (select 1 from public.profiles where id = v_me) then return public.onboarding_state(); end if;

  insert into public.onboarding (user_id) values (v_me) on conflict (user_id) do nothing;
  update public.onboarding set
    step = case when p_step = 'done' then step else coalesce(p_step, step) end,
    name = coalesce(nullif(btrim(p_name), ''), name),
    terms = coalesce(p_terms, terms), terms_at = case when p_terms is distinct from terms and p_terms is not null then now() else terms_at end,
    aim = coalesce(p_aim, aim), level = coalesce(p_level, level), goal = coalesce(p_goal, goal)
  where user_id = v_me returning * into o;
  -- Private Equity and Sales & Trading use the closest lessons until they have their own
  v_track := case o.aim when 'pe' then 'ib' when 'st' then 'markets' when 'er' then 'markets' else o.aim end;

  if exists (select 1 from public.profiles where id = v_me) then
    update public.profiles set display_name = coalesce(nullif(btrim(p_name), ''), display_name), track = coalesce(v_track, track),
      level = coalesce(o.level, level), school = coalesce(nullif(btrim(p_school), ''), school) where id = v_me;
  elsif o.name is not null and o.terms is not null and o.aim is not null and o.level is not null and o.goal is not null then
    -- A streak can't be longer than the app has existed
    v_days := v_today - date '2026-11-08';
    v_last := case when p_phone->>'last' ~ '^\d{4}-\d{2}-\d{2}$' and p_phone->>'last' between '2026-11-09' and to_char(v_today + 1, 'YYYY-MM-DD')
                   then least((p_phone->>'last')::date, v_today) end;
    v_streak := case when v_last is null then 0 else public.lev_count(p_phone->'streak', v_days) end;
    -- A username from the name, with a few digits added if it's taken. People can change it later
    v_base := left(regexp_replace(lower(normalize(o.name, nfd)), '[^a-z0-9]', '', 'g'), 14);
    if length(v_base) < 3 then v_base := 'student'; end if;
    v_user := v_base;
    loop
      begin
        insert into public.profiles (id, display_name, username, school, track, level, xp_total, streak, best_streak, last_active, freezes)
        values (v_me, o.name, v_user, nullif(btrim(p_school), ''), v_track, o.level, public.lev_count(p_phone->'xp', 20000), v_streak,
                greatest(v_streak, public.lev_count(p_phone->'best', v_days)), v_last, public.lev_count(p_phone->'freezes', 2));
        exit;
      exception when unique_violation then
        get stacked diagnostics v_con = constraint_name;
        i := i + 1; if i > 20 then raise exception 'Couldn''t make a username (%). Try again.', v_con; end if;
        v_user := v_base || lpad(floor(random() * 100000)::integer::text, 5, '0');
      end;
    end loop;
    update public.onboarding set name = null where user_id = v_me;   -- the profile has it now
  end if;

  if p_step = 'done' then
    if not exists (select 1 from public.profiles where id = v_me) then raise exception 'Answer the questions first.'; end if;
    update public.onboarding set step = 'done', done_at = now() where user_id = v_me;
  end if;
  return public.onboarding_state();
end $$;

-- A whole number from the phone, between 0 and p_max. Anything else counts as 0
create or replace function public.lev_count(p jsonb, p_max integer) returns integer
language sql immutable set search_path = '' as $$
  select case when p is not null and jsonb_typeof(p) = 'number' then greatest(0, least(trunc((p#>>'{}')::numeric), p_max))::integer else 0 end $$;

-- 6. The name of the club behind an invite code, so the page can ask "Join this club?". 20 tries a day, so codes can't be guessed
create or replace function public.club_by_code(p_code text) returns text
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := public.lev_me(); v text;
begin
  perform public.lev_limit(v_me, 'club-code', 20);
  select name into v from public.clubs where code = upper(btrim(p_code));
  return v;
end $$;

-- 7. Who can run what
do $$
declare f record; app text[] := array['onboarding_state','save_onboarding','club_by_code'];
begin
  for f in select p.oid::regprocedure as sig, p.proname as name from pg_proc p
           where p.pronamespace = 'public'::regnamespace and p.proname = any (app || array['lev_on_profile_gone','lev_count']) loop
    execute format('revoke all on function %s from public, anon, authenticated', f.sig);
    if f.name = any (app) then execute format('grant execute on function %s to authenticated', f.sig); end if;
  end loop;
end $$;

commit;

-- Tell the API about the new functions right away
notify pgrst, 'reload schema';
