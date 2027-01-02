-- Leveraged security hardening. Safe to run more than once.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- It only tightens access: it never deletes data or gives anyone new access to a table.
-- If anything fails, nothing is changed. Afterwards run 02_security_audit.sql.

begin;

-- 1. Row-level security on for every table, and nothing for signed-out visitors.
--    Pages only change these four tables directly; the rest change only through our functions.
do $$
declare t text;
begin
  foreach t in array array['profiles','xp_events','user_progress','follows','market_calls',
                           'clubs','club_members','activities','reactions'] loop
    if to_regclass('public.' || t) is null then
      raise notice 'Table % not found, skipped', t;
      continue;
    end if;
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon', t);
    execute format('revoke truncate, references, trigger on public.%I from authenticated', t);
    if t in ('xp_events','clubs','club_members','activities','reactions') then
      execute format('revoke insert, update, delete on public.%I from authenticated', t);
    end if;
  end loop;
end $$;

-- 2. People can only edit the columns the app lets them edit.
--    Without this, someone could set their own XP or streak, or mark their own market call as right.
revoke insert, update, delete on public.profiles from authenticated;
grant insert (id, display_name, username, school, club, track, level) on public.profiles to authenticated;
grant update (display_name, username, school, club, track, level) on public.profiles to authenticated;

revoke insert, update, delete on public.market_calls from authenticated;
grant insert (user_id, call_date, pick) on public.market_calls to authenticated;

revoke insert, update on public.user_progress from authenticated;
grant insert (user_id, done, updated_at), update (user_id, done, updated_at) on public.user_progress to authenticated;

revoke insert, update on public.follows from authenticated;
grant insert (follower, followee) on public.follows to authenticated;

-- 3. Extra "only your own rows" rules. "Restrictive" means they apply on top of the existing rules,
--    so they can only narrow access.
drop policy if exists lev_own_insert on public.profiles;
create policy lev_own_insert on public.profiles as restrictive for insert to authenticated
  with check (id = (select auth.uid()));
drop policy if exists lev_own_update on public.profiles;
create policy lev_own_update on public.profiles as restrictive for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

drop policy if exists lev_own_rows on public.user_progress;
create policy lev_own_rows on public.user_progress as restrictive for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists lev_own_insert on public.follows;
create policy lev_own_insert on public.follows as restrictive for insert to authenticated
  with check (follower = (select auth.uid()));
drop policy if exists lev_own_delete on public.follows;
create policy lev_own_delete on public.follows as restrictive for delete to authenticated
  using (follower = (select auth.uid()));

drop policy if exists lev_own_rows on public.market_calls;
create policy lev_own_rows on public.market_calls as restrictive for select to authenticated
  using (user_id = (select auth.uid()));
-- Calls are for today only and lock at 4 PM Toronto time
drop policy if exists lev_own_insert on public.market_calls;
create policy lev_own_insert on public.market_calls as restrictive for insert to authenticated
  with check (user_id = (select auth.uid())
    and call_date::text = to_char(now() at time zone 'America/Toronto', 'YYYY-MM-DD')
    and extract(hour from now() at time zone 'America/Toronto') < 16);

-- 4. Functions: signed-in people only, and scoring market calls only for the daily job.
do $$
declare
  f record;
  app_functions text[] := array['award_xp','league_week','school_week','friends_list','friends_feed','react',
    'my_cheers','profile_card','create_club','join_club','leave_club','my_clubs','club_leaderboard',
    'delete_my_account'];
begin
  for f in
    select p.oid::regprocedure as sig, p.proname as name, p.prosecdef as definer, p.proconfig as config,
           pg_get_userbyid(p.proowner) = current_user as mine
    from pg_proc p
    where p.pronamespace = 'public'::regnamespace and p.prokind = 'f'
      and not exists (select 1 from pg_depend d where d.classid = 'pg_proc'::regclass and d.objid = p.oid and d.deptype = 'e')
  loop
    if f.name = any (app_functions) then
      execute format('revoke all on function %s from public, anon', f.sig);
      execute format('grant execute on function %s to authenticated, service_role', f.sig);
    elsif f.name = 'resolve_market_calls' then
      execute format('revoke all on function %s from public, anon, authenticated', f.sig);
      execute format('grant execute on function %s to service_role', f.sig);
    end if;
    -- A fixed search path stops look-alike tables or functions being used inside privileged functions
    if f.definer and f.mine
       and not exists (select 1 from unnest(coalesce(f.config, '{}')) c where c like 'search_path=%') then
      execute format('alter function %s set search_path = public, extensions, pg_temp', f.sig);
    end if;
  end loop;
end $$;

-- 5. Length and character limits, the same ones the pages use.
--    "not valid" = existing rows aren't checked now, but every new or changed row is.
do $$
declare
  bad text := '[<>\u0001-\u001F\u007F-\u009F\u200B\u200E\u200F\u202A-\u202E\u2066-\u2069\uFEFF]';
  c record;
begin
  for c in select * from (values
    ('profiles','display_name','lev_display_name', format('char_length(btrim(display_name)) between 1 and 40 and display_name !~ %L', bad)),
    ('profiles','username','lev_username', 'username ~ ''^[a-z0-9_]{3,20}$'''),
    ('profiles','school','lev_school', format('char_length(school) <= 80 and school !~ %L', bad)),
    ('profiles','club','lev_club', format('char_length(club) <= 80 and club !~ %L', bad)),
    ('profiles','track','lev_track', 'track in (''ib'',''pe'',''st'',''consulting'',''accounting'',''markets'')'),
    ('profiles','level','lev_level', 'level in (''intern'',''analyst'',''partner'')'),
    ('clubs','name','lev_name', format('char_length(btrim(name)) between 2 and 40 and name !~ %L', bad)),
    ('user_progress','done','lev_done', 'octet_length(done::text) <= 200000'),
    ('market_calls','pick','lev_pick', 'pick in (''up'',''down'')'),
    ('follows','followee','lev_not_self', 'follower <> followee')
  ) v(tbl, col, con, rule) loop
    if exists (select 1 from information_schema.columns
               where table_schema = 'public' and table_name = c.tbl and column_name = c.col) then
      execute format('alter table public.%I drop constraint if exists %I', c.tbl, c.con);
      execute format('alter table public.%I add constraint %I check (%s) not valid', c.tbl, c.con, c.rule);
    else
      raise notice 'Column %.% not found, skipped', c.tbl, c.col;
    end if;
  end loop;
end $$;

-- 6. Who is an admin. Nobody is until you add yourself, and the pages can't read or change this list.
--    Any future admin page must check is_admin() inside its database functions, not just hide a link.
create table if not exists public.admins (
  user_id uuid primary key references auth.users (id) on delete cascade
);
alter table public.admins enable row level security;
revoke all on public.admins from public, anon, authenticated;

create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = ''
as $$ select exists (select 1 from public.admins where user_id = (select auth.uid())) $$;
revoke all on function public.is_admin() from public, anon;
grant execute on function public.is_admin() to authenticated, service_role;

commit;

-- Later, when there's an admin page, add yourself by running this with your own sign-in email:
--   insert into public.admins select id from auth.users where email = 'YOUR-SIGN-IN-EMAIL' on conflict do nothing;
