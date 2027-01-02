-- Leveraged: Private Equity and Sales & Trading have their own lessons now, so accounts can use them as tracks.
-- Safe to run more than once. It changes only the track, and only for people who chose Private Equity or Sales & Trading
-- at set-up and are still on the Investment Banking or Markets lessons they were given instead. Each person is moved once.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- Run it after the new lessons are live. If 04_onboarding.sql is ever run again, run this after it, because 04 undoes part of it.
-- If anything fails, nothing is changed.

begin;

-- 1. Allow the two new tracks
do $$ begin
  if to_regclass('public.onboarding') is null then raise exception 'Run sql/04_onboarding.sql first.'; end if;
end $$;
alter table public.profiles drop constraint if exists lev_track;
alter table public.profiles add constraint lev_track
  check (track in ('ib','pe','st','consulting','accounting','markets')) not valid;

-- 2. New people who choose them at set-up get their own lessons. This changes one line of save_onboarding and nothing else
do $$
declare
  f regprocedure := to_regprocedure('public.save_onboarding(text, text, text, text, text, integer, text, jsonb)');
  v text; was text := 'case o.aim when ''pe'' then ''ib'' when ''st'' then ''markets'' when ''er'' then ''markets'' else o.aim end';
  now_is text := 'case o.aim when ''er'' then ''markets'' else o.aim end';
begin
  if f is null then raise exception 'Run sql/04_onboarding.sql first.'; end if;
  v := pg_get_functiondef(f);
  if position(was in v) > 0 then execute replace(v, was, now_is);
  elsif position(now_is in v) = 0 then raise exception 'save_onboarding isn''t what this file expects. Send this message to Claude Code.';
  end if;
end $$;

-- 3. Move the people who chose them before the lessons existed. own_track remembers who has been moved, so running this
--    again never overrides someone who has since picked another track in Settings
alter table public.onboarding add column if not exists own_track boolean not null default false;
with moved as (
  update public.onboarding set own_track = true where aim in ('pe','st') and not own_track returning user_id, aim)
update public.profiles p set track = m.aim from moved m
where p.id = m.user_id and p.track = case m.aim when 'pe' then 'ib' else 'markets' end;
alter table public.onboarding alter column own_track set default true;   -- anyone who joins from now on starts on the right track

commit;

notify pgrst, 'reload schema';
