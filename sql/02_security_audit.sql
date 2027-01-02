-- Leveraged security audit. Read-only: it changes nothing and shows no user data.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- FIX rows are problems. REVIEW rows need a look. INFO rows list the current rules and function code.
-- To get them reviewed: Export → Download CSV, and attach the file to Claude Code.

with tables as (
  select c.oid, c.relname::text as name, c.relrowsecurity as rls from pg_class c
  where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p')
), functions as (
  select p.oid, p.proname::text as name, p.oid::regprocedure::text as sig, p.prosecdef as definer, p.prosrc as src,
         p.prorettype in ('trigger'::regtype, 'event_trigger'::regtype) as is_trigger, pg_get_functiondef(p.oid) as def,
         exists (select 1 from unnest(coalesce(p.proconfig, '{}')) c where c like 'search_path=%') as fixed_path,
         -- The functions the pages call. Everything else is an internal helper. Keep the same list in 07_xp_limits_and_helpers.sql
         p.proname = any (array['award_xp','league_week','school_week','friends_list','friends_feed','react','my_cheers','profile_card','create_club',
           'join_club','leave_club','my_clubs','club_leaderboard','delete_my_account','league_room','friends_today','nudge','start_friend_streak',
           'end_friend_streak','profile_look','save_look','finish_daily_check','onboarding_state','save_onboarding','club_by_code','is_admin',
           'username_available','choose_username']) as for_app,
         -- A table rule, check or default runs as the person using the table, so they must be able to run its function
         exists (select 1 from pg_depend d where d.refclassid = 'pg_proc'::regclass and d.refobjid = p.oid
                   and d.classid in ('pg_policy'::regclass, 'pg_constraint'::regclass, 'pg_attrdef'::regclass, 'pg_rewrite'::regclass)) as in_rule
  from pg_proc p
  where p.pronamespace = 'public'::regnamespace and p.prokind = 'f'
    and not exists (select 1 from pg_depend d where d.classid = 'pg_proc'::regclass and d.objid = p.oid and d.deptype = 'e')
), report (status, check_name, item, detail) as (
  select 'FIX', 'Row-level security is off', name, '' from tables where not rls
  union all
  select 'FIX', 'Signed-out visitors can use this table', name, '' from tables
  where has_any_column_privilege('anon', oid, 'select, insert, update') or has_table_privilege('anon', oid, 'delete')
  union all
  select 'FIX', 'People can change a protected column', c.table_name || '.' || c.column_name, ''
  from information_schema.columns c
  where c.table_schema = 'public'
    and ((c.table_name = 'profiles' and c.column_name not in ('id','display_name','username','school','club','track','level'))
      or (c.table_name = 'market_calls' and c.column_name not in ('user_id','call_date','pick')))
    and has_column_privilege('authenticated', format('public.%I', c.table_name), c.column_name, 'insert, update')
  union all
  select 'FIX', 'People can write to a functions-only table', name, '' from tables
  where name in ('xp_events','clubs','club_members','activities','reactions','admins','league_weeks','league_tiers','league_seats',
                 'friend_streaks','nudges','profile_looks','daily_checks','action_counts','onboarding')
    and (has_any_column_privilege('authenticated', oid, 'insert, update') or has_table_privilege('authenticated', oid, 'delete'))
  union all
  select 'FIX', 'Signed-out visitors can run this privileged function', sig, '' from functions
  where definer and not is_trigger and has_function_privilege('anon', oid, 'execute')
  union all
  select 'FIX', 'People can run an internal helper', sig,
         'Run 07_xp_limits_and_helpers.sql again. If the pages call this function, add it to the list in both files' from functions
  where not for_app and not is_trigger
    and (has_function_privilege('anon', oid, 'execute') or (has_function_privilege('authenticated', oid, 'execute') and not in_rule))
  union all
  select 'REVIEW', 'Signed-in people can run a helper that a table rule needs', sig, 'Check what it gives back' from functions
  where not for_app and not is_trigger and in_rule and has_function_privilege('authenticated', oid, 'execute')
  union all
  select 'FIX', 'Privileged function without a fixed search path', sig, '' from functions where definer and not fixed_path
  union all
  -- Calling lev_me() proves someone is signed in, not that the function limits what they can reach, so those stay listed
  select 'REVIEW', 'Privileged function never uses auth.uid() itself', sig,
         case when src ~* 'lev_me\(\)' then 'Calls lev_me(): check its result limits what is read or written' else '' end from functions
  where definer and not is_trigger and src !~* 'auth\.uid' and has_function_privilege('authenticated', oid, 'execute')
  union all
  select 'REVIEW', 'Column may hold contact details', table_name || '.' || column_name, 'Check who can read it'
  from information_schema.columns where table_schema = 'public' and column_name ~* 'mail|phone'
  union all
  select 'REVIEW', 'View may skip row-level security', c.relname::text, 'Needs security_invoker = true' from pg_class c
  where c.relnamespace = 'public'::regnamespace and c.relkind = 'v'
    and not coalesce(c.reloptions::text ~* 'security_invoker=(true|on|1)', false)
  union all
  select 'INFO', 'Rule', tablename || ': ' || policyname,
         concat_ws(' ', permissive, 'for', cmd, 'to', roles::text, 'using', coalesce(qual, '-'), 'check', coalesce(with_check, '-'))
  from pg_policies where schemaname = 'public'
  union all
  select 'INFO', 'Function code', sig, def from functions
)
select status, check_name, item, detail from (
  select * from report
  union all
  select 'OK', 'No FIX items found', '', '' where not exists (select 1 from report where status = 'FIX')
) r
order by array_position(array['FIX','OK','REVIEW','INFO'], status), check_name, item;
