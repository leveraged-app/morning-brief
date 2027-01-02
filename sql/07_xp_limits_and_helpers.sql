-- Leveraged: limits on XP, and internal helper functions that only the database itself can use.
-- Safe to run more than once. It never changes anyone's XP, streak, lessons, calls or feed.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- If anything fails, nothing is changed. Run 03 and 04 before this, and 02_security_audit.sql after it.
-- If 03_network.sql is ever run again, run this after it, because 03 undoes part of it.
-- It ends with a list of the functions people could run before and can't now.
--
-- How it works: the code of award_xp, league_week and school_week isn't changed. Each one is renamed to a helper the app can't
-- call (lev_award_xp, lev_league_week, lev_school_week), and a new function with the old name checks the caller first.

begin;
set local search_path = '';

-- 1. Stop now, changing nothing, if the database isn't what this file expects
do $$
declare f record; n integer;
begin
  if to_regprocedure('public.finish_daily_check(date, integer)') is null then raise exception 'Run sql/03_network.sql first.'; end if;
  if to_regprocedure('public.save_onboarding(text, text, text, text, text, integer, text, jsonb)') is null then raise exception 'Run sql/04_onboarding.sql first.'; end if;
  for f in select * from (values ('award_xp'), ('league_week'), ('school_week')) v(name) loop
    select count(*) into n from pg_proc where pronamespace = 'public'::regnamespace and proname = f.name;
    if n <> 1 then raise exception 'Expected one function called %, found %. Send this message to Claude Code.', f.name, n; end if;
  end loop;
end $$;

-- What people could run before this file, for the list at the end
drop table if exists pg_temp.lev_before;
create temp table lev_before as
  select p.oid, p.proname::text as name, has_function_privilege('anon', p.oid, 'execute') as anon, has_function_privilege('authenticated', p.oid, 'execute') as member
  from pg_proc p where p.pronamespace = 'public'::regnamespace and p.prokind = 'f'
    and not exists (select 1 from pg_depend d where d.classid = 'pg_proc'::regclass and d.objid = p.oid and d.deptype = 'e');

-- 2. XP. The pages send a lesson id, or "import" for XP from before someone had an account. Nothing else is paid here:
--      a lesson   once a day each, up to 300 XP at a time (a lesson is up to 70; the rest is for chests waiting to be added)
--      a day      up to 600 XP from lessons, about 8 perfect ones
--      "import"   only while the account has no XP at all
--    Over a limit nothing is added and nobody sees an error. The Daily check and market calls don't use up the 600.
do $$
declare f pg_proc; ret text; same text;
begin
  select * into f from pg_proc where pronamespace = 'public'::regnamespace and proname = 'award_xp';
  if not exists (select 1 from pg_proc where pronamespace = 'public'::regnamespace and proname = 'lev_award_xp') then
    if f.pronargs <> 2 or f.proargnames[1:2] is distinct from array['p_amount','p_source'] or f.proretset then
      raise exception 'award_xp isn''t what this file expects: (%) returns %. Send this message to Claude Code.', pg_get_function_arguments(f.oid), pg_get_function_result(f.oid);
    end if;
    alter function public.award_xp rename to lev_award_xp;
  end if;
  select * into f from pg_proc where pronamespace = 'public'::regnamespace and proname = 'lev_award_xp';
  ret := pg_get_function_result(f.oid);
  same := case ret when 'public.profiles' then 'v' when 'jsonb' then 'to_jsonb(v)' when 'json' then 'to_json(v)' end;   -- the profile, unchanged
  if same is null then raise exception 'award_xp returns %. Send this message to Claude Code.', ret; end if;
  execute format($f$
    create or replace function public.award_xp(%1$s) returns %2$s
    language plpgsql security definer set search_path = '' as $b$
    declare v_me uuid := auth.uid(); v public.profiles; v_used integer; v_pay integer;
    begin
      if v_me is null then raise exception 'Sign in to do that.' using errcode = '42501'; end if;
      select * into v from public.profiles where id = v_me for update;   -- one at a time per person
      if v.id is null then raise exception 'Sign in to do that.' using errcode = '42501'; end if;
      if p_amount is null or p_amount < 1 then raise exception 'That isn''t an amount of XP.'; end if;
      if p_source = 'import' then
        if v.xp_total is distinct from 0 then return %3$s; end if;
        return public.lev_award_xp(p_amount, p_source);
      end if;
      if p_source is null or p_source !~ '^u[A-Z0-9]{1,6}l[0-9]{1,2}$' then raise exception 'XP comes from lessons.'; end if;
      delete from public.action_counts where user_id = v_me and day < public.lev_today();
      if exists (select 1 from public.action_counts where user_id = v_me and action = 'xp:' || p_source and day = public.lev_today()) then return %3$s; end if;
      select coalesce(sum(n), 0) into v_used from public.action_counts where user_id = v_me and action like 'xp:%%' and day = public.lev_today();
      v_pay := least(p_amount, 300, 600 - v_used);
      if v_pay < 1 then return %3$s; end if;
      insert into public.action_counts (user_id, action, day, n) values (v_me, 'xp:' || p_source, public.lev_today(), v_pay);
      return public.lev_award_xp(v_pay, p_source);
    end $b$ $f$, pg_get_function_arguments(f.oid), ret, same);
end $$;

-- The Daily check already pays once per brief, so it keeps adding its XP directly. This changes one call and nothing else
do $$
declare v text := pg_get_functiondef('public.finish_daily_check(date, integer)'::regprocedure);
begin
  if position('public.award_xp(' in v) > 0 then execute replace(v, 'public.award_xp(', 'public.lev_award_xp(');
  elsif position('public.lev_award_xp(' in v) = 0 then raise exception 'finish_daily_check isn''t what this file expects. Send this message to Claude Code.';
  end if;
end $$;

-- 3. The week's league and school rankings are for signed-in people with a profile, like the other league functions
do $$
declare f pg_proc; v_name text;
begin
  foreach v_name in array array['league_week','school_week'] loop
    if not exists (select 1 from pg_proc where pronamespace = 'public'::regnamespace and proname = 'lev_' || v_name) then
      select * into f from pg_proc where pronamespace = 'public'::regnamespace and proname = v_name;
      if f.pronargs <> 0 then raise exception '% takes (%), which this file doesn''t expect. Send this message to Claude Code.', v_name, pg_get_function_arguments(f.oid); end if;
      execute format('alter function public.%I() rename to %I', v_name, 'lev_' || v_name);
    end if;
    select * into f from pg_proc where pronamespace = 'public'::regnamespace and proname = 'lev_' || v_name;
    execute format('create or replace function public.%I() returns %s language plpgsql %s security definer set search_path = '''' as $b$
      begin perform public.lev_me(); %s end $b$', v_name, pg_get_function_result(f.oid), case f.provolatile when 'v' then 'volatile' else 'stable' end,
      format(case when f.proretset then 'return query select * from public.%I();' else 'return public.%I();' end, 'lev_' || v_name));
  end loop;
end $$;

-- 4. Who can run what. Signed-in people can run the functions the pages call, and no others. A new function for the pages must be
--    added to this list and to the same one in 02_security_audit.sql
do $$
declare
  f record; g text;
  app text[] := array['award_xp','league_week','school_week','friends_list','friends_feed','react','my_cheers','profile_card','create_club',
    'join_club','leave_club','my_clubs','club_leaderboard','delete_my_account','league_room','friends_today','nudge','start_friend_streak',
    'end_friend_streak','profile_look','save_look','finish_daily_check','onboarding_state','save_onboarding','club_by_code','is_admin',
    'username_available','choose_username'];
begin
  for f in
    select p.oid, p.oid::regprocedure as sig, p.proname::text as name, has_function_privilege('authenticated', p.oid, 'execute') as member,
           -- A table rule, check or default runs as the person using the table, so it stops working if they can't run its function
           exists (select 1 from pg_depend d where d.refclassid = 'pg_proc'::regclass and d.refobjid = p.oid
                     and d.classid in ('pg_policy'::regclass, 'pg_constraint'::regclass, 'pg_attrdef'::regclass, 'pg_rewrite'::regclass)) as in_rule
    from pg_proc p
    where p.pronamespace = 'public'::regnamespace and p.prokind = 'f' and pg_has_role(current_user, p.proowner, 'member')
      and not exists (select 1 from pg_depend d where d.classid = 'pg_proc'::regclass and d.objid = p.oid and d.deptype = 'e')
  loop
    if f.name = any (app) or (f.in_rule and f.member) then
      execute format('revoke all on function %s from public, anon', f.sig);
      execute format('grant execute on function %s to authenticated', f.sig);
    else
      -- The same goes for a function that runs as the person and uses this one
      select string_agg(p.proname, ', ') into g from pg_proc p
        where p.pronamespace = 'public'::regnamespace and not p.prosecdef and p.oid <> f.oid and p.prosrc ~ ('\m' || f.name || '\M')
          and (p.proname = any (app) or p.prorettype = 'trigger'::regtype);
      if g is not null then raise exception '% is used by %, which runs as the signed-in person. Send this message to Claude Code.', f.name, g; end if;
      execute format('revoke all on function %s from public, anon, authenticated', f.sig);
    end if;
    -- The daily job scores market calls with the service key
    if f.name = 'resolve_market_calls' then execute format('grant execute on function %s to service_role', f.sig); end if;
  end loop;
end $$;

commit;

-- Tell the API about the new functions right away
notify pgrst, 'reload schema';

-- 5. What changed
with now_ as (
  select b.*, p.proname::text as new_name, has_function_privilege('anon', p.oid, 'execute') as anon_now, has_function_privilege('authenticated', p.oid, 'execute') as member_now,
         exists (select 1 from pg_depend d where d.refclassid = 'pg_proc'::regclass and d.refobjid = p.oid
                   and d.classid in ('pg_policy'::regclass, 'pg_constraint'::regclass, 'pg_attrdef'::regclass, 'pg_rewrite'::regclass)) as in_rule
  from pg_temp.lev_before b join pg_proc p on p.oid = b.oid
), rows_ as (
  select new_name as function, case when anon then 'Anyone' else 'Signed-in people' end as before,
         case when not member_now then 'Only the database' when in_rule then 'Signed-in people, because a table rule needs it' else 'Signed-in people' end as now from now_
  where (anon and not anon_now) or (member and not member_now) or (member_now and in_rule)
)
select * from rows_ union all select 'Nothing to change', '', '' where not exists (select 1 from rows_) order by 1;
