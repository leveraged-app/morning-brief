-- Leveraged: people pick their own username while setting up, and no two people can have the same one.
-- Safe to run more than once. It never changes the username, XP or anything else of someone who already has an account.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- If anything fails, nothing is changed. Run 04 before this, and 02_security_audit.sql after it.
-- If 04_onboarding.sql or 07_xp_limits_and_helpers.sql is ever run again, run this after it, because they undo part of it.
--
-- How it stays safe: the pages get two new functions. Each one checks who is calling, and only ever changes that person's own row.

begin;

-- 1. Stop now, changing nothing, if the database isn't what this file expects
do $$
declare v text;
begin
  if to_regprocedure('public.onboarding_state()') is null
     or to_regprocedure('public.save_onboarding(text, text, text, text, text, integer, text, jsonb)') is null then raise exception 'Run sql/04_onboarding.sql first.'; end if;
  select string_agg(n, ', ') into v from (select lower(username) as n from public.profiles group by 1 having count(*) > 1) x;
  if v is not null then raise exception 'More than one person has these usernames: %. Send this message to Claude Code.', v; end if;
end $$;

-- 2. One person per username, whatever the capitals. This holds however a username is set
create unique index if not exists lev_username_once on public.profiles (lower(username));

-- 3. The username someone picked, kept only until their profile exists
alter table public.onboarding add column if not exists username text;
alter table public.onboarding drop constraint if exists lev_ob_username;
alter table public.onboarding add constraint lev_ob_username check (username ~ '^[a-z0-9_]{3,20}$');
alter table public.onboarding drop constraint if exists lev_ob_step;
alter table public.onboarding add constraint lev_ob_step check (step in ('name','username','track','level','goal','school','club','done'));

-- 4. Nobody else has it, and nobody else picked it in the last day and is still setting up
create or replace function public.lev_username_free(p_username text, p_me uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select not exists (select 1 from public.profiles where lower(username) = p_username and id <> p_me)
     and not exists (select 1 from public.onboarding where username = p_username and user_id <> p_me and created_at > now() - interval '1 day') $$;

-- For "available" or "taken" while they type. False for anything that can't be a username.
-- It gives away nothing new: signed-in people can already search for usernames on Network
create or replace function public.username_available(p_username text) returns boolean
language plpgsql stable security definer set search_path = '' as $$
declare v_me uuid := auth.uid(); v text := lower(btrim(p_username));
begin
  if v_me is null then raise exception 'Sign in to do that.' using errcode = '42501'; end if;
  return coalesce(v ~ '^[a-z0-9_]{3,20}$', false) and public.lev_username_free(v, v_me);
end $$;

-- Saves it. True = it's theirs, false = someone else has it
create or replace function public.choose_username(p_username text) returns boolean
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := auth.uid(); v text := lower(btrim(p_username));
begin
  if v_me is null then raise exception 'Sign in to do that.' using errcode = '42501'; end if;
  if v is null or v !~ '^[a-z0-9_]{3,20}$' then raise exception 'Usernames are 3 to 20 letters, numbers or underscores.'; end if;
  perform pg_advisory_xact_lock(hashtextextended('lev-onboarding' || v_me::text, 0));   -- takes turns with save_onboarding
  if not public.lev_username_free(v, v_me) then return false; end if;
  if exists (select 1 from public.profiles where id = v_me) then
    update public.profiles set username = v where id = v_me;
  else
    insert into public.onboarding (user_id, username) values (v_me, v) on conflict (user_id) do update set username = excluded.username;
  end if;
  return true;
exception when unique_violation then return false;   -- someone took it at the same moment
end $$;

-- 5. Set-up uses the username they picked, and remembers it. These change four lines and nothing else.
--    Without a picked one, a username is still made from the name, so a phone with an older page can finish
do $$
declare c record; v text;
begin
  for c in select * from (values
    ('public.save_onboarding(text, text, text, text, text, integer, text, jsonb)', 'v_user := v_base;', 'v_user := coalesce(o.username, v_base);'),
    ('public.save_onboarding(text, text, text, text, text, integer, text, jsonb)', 'i := i + 1; if i > 20',
      'if o.username is not null then raise exception ''That username was just taken.'' using errcode = ''23505''; end if;' || chr(10) || '        i := i + 1; if i > 20'),
    ('public.save_onboarding(text, text, text, text, text, integer, text, jsonb)', 'set name = null where', 'set name = null, username = null where'),
    ('public.onboarding_state()', '''aim'', o.aim,', '''username'', coalesce(p.username, o.username), ''aim'', o.aim,')
  ) x(fn, was, now_is) loop
    v := pg_get_functiondef(c.fn::regprocedure);
    if position(c.now_is in v) > 0 then continue; end if;   -- already done
    if position(c.was in v) = 0 then raise exception '% isn''t what this file expects. Send this message to Claude Code.', split_part(c.fn, '(', 1); end if;
    execute replace(v, c.was, c.now_is);
  end loop;
end $$;

-- 6. Who can run what
revoke all on function public.lev_username_free(text, uuid), public.username_available(text), public.choose_username(text) from public, anon, authenticated;
grant execute on function public.username_available(text), public.choose_username(text) to authenticated;

commit;

-- Tell the API about the new functions right away
notify pgrst, 'reload schema';
