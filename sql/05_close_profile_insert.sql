-- Leveraged: only the set-up questions can make a profile now. That way nobody can join without the 16+ and Terms step.
-- Safe to run more than once. It changes no data, and people who already have a profile notice nothing.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- Run it only AFTER the new sign-up has been live for a day. Before that, a phone still showing the old page couldn't join.
-- If 01_security_hardening.sql is ever run again, run this after it, because 01 opens this again.

begin;

do $$ begin
  if to_regprocedure('public.onboarding_state()') is null then raise exception 'Run sql/04_onboarding.sql first.'; end if;
end $$;

revoke insert on public.profiles from public, anon, authenticated;
revoke insert (id, display_name, username, school, club, track, level) on public.profiles from authenticated;

commit;
