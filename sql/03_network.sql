-- Leveraged Network: weekly league tiers, friend streaks, nudges, profile looks and the daily check.
-- Safe to run more than once. It never deletes or changes anyone's XP, streak, follows, clubs or feed.
-- How to run: Supabase → SQL Editor → Run SQL → paste this whole file → Run.
-- If anything fails, nothing is changed. Afterwards run 07_xp_limits_and_helpers.sql, then 02_security_audit.sql.
--
-- How it stays safe: every new table has row-level security on and no direct access at all. The pages can only
-- use the eight functions in section 8, which check who is calling. No existing table, rule or function is changed.
-- The one thing added to an existing table is a trigger on profiles that counts friend streaks.

begin;

-- 1. Tables. Everything here is deleted with the account it belongs to.
create table if not exists public.league_weeks (
  week date primary key,                       -- the Monday it starts (Toronto time)
  shared boolean not null,                     -- true: everyone plays in one group while there are few players
  settled boolean not null default false       -- true once people have moved up or down
);
create table if not exists public.league_tiers (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  tier smallint not null default 1 check (tier between 1 and 4),   -- 1 Bronze, 2 Silver, 3 Gold, 4 Diamond
  last_week date, last_from smallint, last_place integer           -- how their last finished week went
);
create table if not exists public.league_seats (
  week date not null references public.league_weeks (week) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  tier smallint not null check (tier between 1 and 4),
  room integer not null,                       -- 0 = the shared group, otherwise groups of up to 30 per tier
  primary key (week, user_id)
);
create index if not exists league_seats_room on public.league_seats (week, tier, room);

create table if not exists public.friend_streaks (
  user_a uuid not null references public.profiles (id) on delete cascade,   -- who asked
  user_b uuid not null references public.profiles (id) on delete cascade,   -- who was asked
  active boolean not null default false,       -- false until the other person says yes
  days integer not null default 0 check (days >= 0),
  last_day date,                               -- the last day both did a lesson
  created_at timestamptz not null default now(),
  primary key (user_a, user_b),
  check (user_a <> user_b)
);
create unique index if not exists friend_streaks_pair on public.friend_streaks (least(user_a, user_b), greatest(user_a, user_b));
create index if not exists friend_streaks_b on public.friend_streaks (user_b);

create table if not exists public.nudges (
  from_user uuid not null references public.profiles (id) on delete cascade,
  to_user uuid not null references public.profiles (id) on delete cascade,
  day date not null,
  created_at timestamptz not null default now(),
  primary key (from_user, to_user, day),
  check (from_user <> to_user)
);
create index if not exists nudges_to on public.nudges (to_user, created_at);

create table if not exists public.profile_looks (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  cover text not null default 'slate' constraint lev_cover check (cover in ('slate','navy','steel','plum','bronze','graphite')),
  pins text[] not null default '{}' constraint lev_pins check (cardinality(pins) <= 3)
);
create table if not exists public.daily_checks (
  user_id uuid not null references public.profiles (id) on delete cascade,
  day date not null,                           -- the brief it was built from
  correct smallint not null check (correct between 0 and 3),
  primary key (user_id, day)
);
create table if not exists public.action_counts (   -- daily limits per person
  user_id uuid not null references public.profiles (id) on delete cascade,
  action text not null, day date not null, n integer not null default 1,
  primary key (user_id, action, day)
);

-- 2. Row-level security on, and no direct access for anyone using the app
do $$
declare t text;
begin
  foreach t in array array['league_weeks','league_tiers','league_seats','friend_streaks','nudges',
                           'profile_looks','daily_checks','action_counts'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from public, anon, authenticated', t);
  end loop;
end $$;

-- 3. XP earned between two moments, per person. Looks up what the columns of xp_events are called, and stops
--    (changing nothing) if it can't tell. XP copied from a phone at sign-up ("import") doesn't count for leagues.
do $$
declare c_xp text; c_at text; c_src text;
begin
  if to_regclass('public.xp_events') is null then raise exception 'There is no xp_events table. Send this message to Claude Code.'; end if;
  if not exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'xp_events' and column_name = 'user_id') then
    raise exception 'xp_events has no user_id column. Send this message to Claude Code.';
  end if;
  select column_name into c_xp from information_schema.columns where table_schema = 'public' and table_name = 'xp_events'
    and column_name in ('amount','xp','points') and data_type in ('integer','bigint','smallint','numeric')
    order by array_position(array['amount','xp','points'], column_name::text) limit 1;
  select column_name into c_at from information_schema.columns where table_schema = 'public' and table_name = 'xp_events'
    and column_name in ('created_at','earned_at','awarded_at','at','ts') and data_type = 'timestamp with time zone'
    order by array_position(array['created_at','earned_at','awarded_at','at','ts'], column_name::text) limit 1;
  select column_name into c_src from information_schema.columns where table_schema = 'public' and table_name = 'xp_events'
    and column_name in ('source','reason','kind') and data_type in ('text','character varying')
    order by array_position(array['source','reason','kind'], column_name::text) limit 1;
  if c_xp is null or c_at is null then
    raise exception 'Could not tell which xp_events columns hold the XP and the time (found: %). Send this message to Claude Code.',
      (select string_agg(column_name || ' ' || data_type, ', ' order by ordinal_position)
       from information_schema.columns where table_schema = 'public' and table_name = 'xp_events');
  end if;
  execute format($f$
    create or replace function public.lev_xp_between(p_from timestamptz, p_to timestamptz)
    returns table (user_id uuid, xp bigint, last_at timestamptz)
    language sql stable security definer set search_path = ''
    as $b$ select e.user_id, sum(e.%1$I)::bigint, max(e.%2$I) from public.xp_events e
           where e.%2$I >= p_from and e.%2$I < p_to %3$s
           group by e.user_id having sum(e.%1$I) > 0 $b$ $f$,
    c_xp, c_at, case when c_src is null then '' else format('and e.%I is distinct from ''import''', c_src) end);
end $$;

-- 4. Small helpers. The app can't call these.
create or replace function public.lev_today() returns date
language sql stable set search_path = '' as $$ select (now() at time zone 'America/Toronto')::date $$;

create or replace function public.lev_monday(p_day date) returns timestamptz
language sql stable set search_path = '' as $$ select p_day::timestamp at time zone 'America/Toronto' $$;

-- The signed-in person, or an error. Every function the app can call starts with this.
create or replace function public.lev_me() returns uuid
language plpgsql stable security definer set search_path = '' as $$
declare v uuid := auth.uid();
begin
  if v is null or not exists (select 1 from public.profiles where id = v) then
    raise exception 'Sign in to do that.' using errcode = '42501';
  end if;
  return v;
end $$;

-- "Friends" means both people follow each other
create or replace function public.lev_mutual(a uuid, b uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.follows where follower = a and followee = b)
     and exists (select 1 from public.follows where follower = b and followee = a) $$;

create or replace function public.lev_limit(p_user uuid, p_action text, p_max integer) returns void
language plpgsql security definer set search_path = '' as $$
declare v integer;
begin
  delete from public.action_counts where user_id = p_user and day < public.lev_today();
  insert into public.action_counts as c (user_id, action, day) values (p_user, p_action, public.lev_today())
    on conflict (user_id, action, day) do update set n = c.n + 1 returning c.n into v;
  if v > p_max then raise exception 'That''s enough for today. Try again tomorrow.'; end if;
end $$;

-- 5. Leagues. How many of a group of n move up and down: a quarter of the group, at most 7 up and 5 down.
create or replace function public.lev_zone(n bigint, p_up boolean) returns integer
language sql immutable set search_path = '' as $$
  select case when p_up then case when n < 2 then 0 else least(7, ceil(n / 4.0))::integer end
              else case when n < 4 then 0 else least(5, floor(n / 4.0))::integer end end $$;

-- Give everyone with XP that week a place in a group
create or replace function public.lev_seat(p_week date) returns void
language plpgsql security definer set search_path = '' as $$
declare v_shared boolean;
begin
  insert into public.league_weeks (week, shared)
    values (p_week, (select count(*) < 40 from public.lev_xp_between(public.lev_monday(p_week - 7), public.lev_monday(p_week))))
    on conflict (week) do nothing;
  select shared into v_shared from public.league_weeks where week = p_week;
  insert into public.league_tiers (user_id)
    select p.id from public.lev_xp_between(public.lev_monday(p_week), public.lev_monday(p_week + 7)) x
    join public.profiles p on p.id = x.user_id on conflict (user_id) do nothing;
  insert into public.league_seats (week, user_id, tier, room)
    select p_week, t.user_id, t.tier, case when v_shared then 0 else
      1 + ((select count(*) from public.league_seats s where s.week = p_week and s.tier = t.tier)
           + row_number() over (partition by t.tier order by x.last_at, t.user_id) - 1) / 30 end
    from public.lev_xp_between(public.lev_monday(p_week), public.lev_monday(p_week + 7)) x
    join public.league_tiers t on t.user_id = x.user_id
    where not exists (select 1 from public.league_seats s where s.week = p_week and s.user_id = t.user_id);
end $$;

-- Final order of every group in a week. Ties go to whoever got there first.
create or replace function public.lev_places(p_week date)
returns table (user_id uuid, tier smallint, room integer, xp bigint, place bigint, players bigint)
language sql stable security definer set search_path = '' as $$
  select s.user_id, s.tier, s.room, x.xp,
         row_number() over (partition by case when s.room = 0 then 0 else s.tier end, s.room order by x.xp desc, x.last_at, s.user_id),
         count(*) over (partition by case when s.room = 0 then 0 else s.tier end, s.room)
  from public.league_seats s
  join public.lev_xp_between(public.lev_monday(p_week), public.lev_monday(p_week + 7)) x on x.user_id = s.user_id
  where s.week = p_week $$;

-- Close any finished weeks (people move up or down once), then seat this week's players
create or replace function public.lev_league_roll() returns date
language plpgsql security definer set search_path = '' as $$
declare v_this date := date_trunc('week', public.lev_today())::date; v_week date;
begin
  perform pg_advisory_xact_lock(hashtextextended('lev_league', 0));   -- one at a time, so a week can't be closed twice
  loop
    select min(week) into v_week from public.league_weeks where not settled and week < v_this;
    exit when v_week is null;
    perform public.lev_seat(v_week);
    -- A week with no XP drops one tier. Runs first, so it can't touch the people moved below.
    update public.league_tiers t set tier = greatest(t.tier - 1, 1), last_week = v_week, last_from = t.tier, last_place = null
      where not exists (select 1 from public.league_seats s where s.week = v_week and s.user_id = t.user_id);
    update public.league_tiers t
      set tier = least(4, greatest(1, r.tier + case when r.place <= public.lev_zone(r.players, true) then 1
                                                    when r.place > r.players - public.lev_zone(r.players, false) then -1 else 0 end)),
          last_week = v_week, last_from = r.tier, last_place = r.place
      from public.lev_places(v_week) r where r.user_id = t.user_id;
    update public.league_weeks set settled = true where week = v_week;
    if v_week + 7 < v_this then perform public.lev_seat(v_week + 7); end if;
  end loop;
  perform public.lev_seat(v_this);
  delete from public.league_weeks where week < v_this - 56;
  return v_this;
end $$;

-- 6. Friend streaks. The count goes up on each day both people did a lesson, whoever finishes second.
create or replace function public.lev_streak_day(p_user uuid, p_day date) returns void
language plpgsql security definer set search_path = '' as $$
declare r record; v_other uuid;
begin
  -- "for update" makes two friends finishing at the same moment take turns, so the day is never missed
  for r in select * from public.friend_streaks where active and p_user in (user_a, user_b) for update loop
    v_other := case when r.user_a = p_user then r.user_b else r.user_a end;
    if r.last_day is not null and r.last_day >= p_day then continue; end if;
    if exists (select 1 from public.profiles where id = v_other and last_active::date = p_day) and public.lev_mutual(p_user, v_other) then
      update public.friend_streaks set days = case when r.last_day = p_day - 1 then r.days + 1 else 1 end, last_day = p_day
        where user_a = r.user_a and user_b = r.user_b;
    end if;
  end loop;
end $$;

create or replace function public.lev_on_active() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  perform public.lev_streak_day(new.id, new.last_active::date);
  return null;
exception when others then
  raise warning 'friend streak not counted: %', sqlerrm;   -- never let this get in the way of earning XP
  return null;
end $$;
drop trigger if exists lev_friend_streak on public.profiles;
create trigger lev_friend_streak after update on public.profiles
  for each row when (new.last_active is not null and new.last_active is distinct from old.last_active)
  execute function public.lev_on_active();

-- 7. Shared by the two functions that show it
create or replace function public.lev_person(p_user uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('user_id', id, 'display_name', display_name, 'username', username) from public.profiles where id = p_user $$;

-- 8. The functions the app calls

-- This week's group: standings, zones, time left, and how last week went
create or replace function public.league_room() returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare v_me uuid := public.lev_me(); v_week date; v_shared boolean; v_tier smallint; v_room integer; v_rows jsonb; v_n bigint; v_last jsonb;
begin
  v_week := public.lev_league_roll();
  select shared into v_shared from public.league_weeks where week = v_week;
  select tier, case when last_week = v_week - 7 then jsonb_build_object('week', last_week, 'from', last_from, 'to', tier, 'place', last_place) end
    into v_tier, v_last from public.league_tiers where user_id = v_me;
  v_tier := coalesce(v_tier, 1);
  -- No XP yet this week: show the group they'd join
  select coalesce((select room from public.league_seats where week = v_week and user_id = v_me),
                  case when v_shared then 0 else (select coalesce(max(room), 1) from public.league_seats where week = v_week and tier = v_tier) end)
    into v_room;
  select coalesce(max(r.players), 0), coalesce(jsonb_agg(jsonb_build_object('user_id', r.user_id, 'display_name', p.display_name,
           'school', p.school, 'tier', r.tier, 'xp', r.xp, 'place', r.place) order by r.place) filter (where r.place <= 100 or r.user_id = v_me), '[]')
    into v_n, v_rows
    from public.lev_places(v_week) r join public.profiles p on p.id = r.user_id
    where r.room = v_room and (v_shared or r.tier = v_tier);
  return jsonb_build_object('week', v_week, 'ends', public.lev_monday(v_week + 7), 'tier', v_tier, 'shared', v_shared, 'players', v_n,
    'up', public.lev_zone(v_n, true), 'down', public.lev_zone(v_n, false), 'last', v_last, 'rows', v_rows);
end $$;

-- Everything about my friends today: who I can nudge, who nudged me, and my friend streak
create or replace function public.friends_today() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare v_me uuid := public.lev_me(); v_today date := public.lev_today();
begin
  return jsonb_build_object(
    'me_done', (select coalesce(last_active::date = v_today, false) from public.profiles where id = v_me),
    'friends', (select coalesce(jsonb_agg(public.lev_person(p.id) || jsonb_build_object('done', coalesce(p.last_active::date = v_today, false),
        'nudged', exists (select 1 from public.nudges n where n.from_user = v_me and n.to_user = p.id and n.day = v_today)) order by p.display_name), '[]')
      from public.follows f join public.profiles p on p.id = f.followee where f.follower = v_me and public.lev_mutual(v_me, p.id)),
    'nudges', (select coalesce(jsonb_agg(public.lev_person(n.from_user) || jsonb_build_object('created_at', n.created_at) order by n.created_at desc), '[]')
      from public.nudges n where n.to_user = v_me and n.created_at > now() - interval '18 hours' and public.lev_mutual(v_me, n.from_user)),
    'streak', (select public.lev_person(o.id) || jsonb_build_object('days', case when s.last_day >= v_today - 1 then s.days else 0 end,
        'today', coalesce(s.last_day = v_today, false))
      from public.friend_streaks s join public.profiles o on o.id = case when s.user_a = v_me then s.user_b else s.user_a end
      where s.active and v_me in (s.user_a, s.user_b) and public.lev_mutual(v_me, o.id) limit 1),
    'invites', (select coalesce(jsonb_agg(public.lev_person(s.user_a) order by s.created_at), '[]')
      from public.friend_streaks s where not s.active and s.user_b = v_me and public.lev_mutual(v_me, s.user_a)),
    'asked', (select public.lev_person(s.user_b) from public.friend_streaks s where not s.active and s.user_a = v_me and public.lev_mutual(v_me, s.user_b) limit 1));
end $$;

-- Remind a friend to do today's lesson: once a day per friend, and not if they've already done one
create or replace function public.nudge(p_user uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := public.lev_me();
begin
  if p_user is null or p_user = v_me or not public.lev_mutual(v_me, p_user) then
    raise exception 'You can only nudge friends who follow you back.';
  end if;
  if exists (select 1 from public.profiles where id = p_user and last_active::date = public.lev_today()) then
    raise exception 'They''ve already done today''s lesson.';
  end if;
  perform public.lev_limit(v_me, 'nudge', 30);
  delete from public.nudges where from_user = v_me and day < public.lev_today() - 7;
  insert into public.nudges (from_user, to_user, day) values (v_me, p_user, public.lev_today()) on conflict do nothing;
end $$;

-- Ask a friend to start a streak, or say yes if they've already asked. One friend streak at a time.
create or replace function public.start_friend_streak(p_user uuid) returns text
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := public.lev_me();
begin
  if p_user is null or p_user = v_me or not public.lev_mutual(v_me, p_user) then
    raise exception 'You both need to follow each other first.';
  end if;
  perform public.lev_limit(v_me, 'friend_streak', 20);
  perform pg_advisory_xact_lock(hashtextextended('lev_friend_streak', 0));   -- so nobody can end up in two
  -- Streaks with someone who is no longer a friend are over
  delete from public.friend_streaks s where (v_me in (s.user_a, s.user_b) or p_user in (s.user_a, s.user_b)) and not public.lev_mutual(s.user_a, s.user_b);
  if exists (select 1 from public.friend_streaks where active and v_me in (user_a, user_b)) then
    raise exception 'You already have a friend streak. End it first.';
  end if;
  if exists (select 1 from public.friend_streaks where not active and user_a = p_user and user_b = v_me) then
    if exists (select 1 from public.friend_streaks where active and p_user in (user_a, user_b)) then
      raise exception 'That invite isn''t open any more.';
    end if;
    update public.friend_streaks set active = true, days = 0, last_day = null where user_a = p_user and user_b = v_me;
    delete from public.friend_streaks where not active and user_a in (v_me, p_user);
    perform public.lev_streak_day(v_me, public.lev_today()) from public.profiles where id = v_me and last_active::date = public.lev_today();
    return 'started';
  end if;
  delete from public.friend_streaks where not active and user_a = v_me;   -- one open invite at a time
  insert into public.friend_streaks (user_a, user_b) values (v_me, p_user);
  return 'asked';
end $$;

-- End a streak, take back an invite, or turn one down
create or replace function public.end_friend_streak(p_user uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := public.lev_me();
begin
  delete from public.friend_streaks where (user_a = v_me and user_b = p_user) or (user_a = p_user and user_b = v_me);
end $$;

-- The extra parts of a profile: league tier, cover colour and pinned badges
create or replace function public.profile_look(p_user uuid) returns jsonb
language plpgsql stable security definer set search_path = '' as $$
begin
  perform public.lev_me();
  return (select jsonb_build_object('tier', coalesce(t.tier, 1), 'cover', coalesce(l.cover, 'slate'), 'pins', to_jsonb(coalesce(l.pins, '{}')))
    from public.profiles p left join public.league_tiers t on t.user_id = p.id left join public.profile_looks l on l.user_id = p.id where p.id = p_user);
end $$;

-- Change my own cover colour and pinned badges. Only badges I've earned can be pinned.
create or replace function public.save_look(p_cover text, p_pins text[]) returns void
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := public.lev_me(); v_pins text[] := coalesce(p_pins, '{}'); v_mine jsonb;
begin
  if p_cover is null or p_cover not in ('slate','navy','steel','plum','bronze','graphite') then raise exception 'Pick one of the cover colours.'; end if;
  if cardinality(v_pins) > 3 or cardinality(v_pins) <> (select count(distinct x) from unnest(v_pins) x) then raise exception 'You can pin up to 3 badges.'; end if;
  if cardinality(v_pins) > 0 then
    select to_jsonb(c) into v_mine from public.profile_card(v_me) c;
    if exists (select 1 from unnest(v_pins) x where not coalesce(v_mine -> 'badges' ? x, false)) then raise exception 'You can only pin badges you''ve earned.'; end if;
  end if;
  perform public.lev_limit(v_me, 'look', 100);
  insert into public.profile_looks as l (user_id, cover, pins) values (v_me, p_cover, v_pins)
    on conflict (user_id) do update set cover = excluded.cover, pins = excluded.pins;
end $$;

-- XP for the Today page's Daily check: once per brief, whatever the device. 5 XP for finishing and 5 for each right answer.
-- Only a recent brief pays (4 days back covers a long weekend), and never one older than the last check they did.
create or replace function public.finish_daily_check(p_day date, p_right integer) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare v_me uuid := public.lev_me(); v_new integer; v_last date; v_profile jsonb;
begin
  if p_right is null or p_right not between 0 and 3 or p_day is null or p_day > public.lev_today() or p_day < public.lev_today() - 4 then
    raise exception 'That check isn''t open.' using errcode = 'LV001';   -- the page looks for this code
  end if;
  perform 1 from public.profiles where id = v_me for update;   -- one at a time per person
  select max(day) into v_last from public.daily_checks where user_id = v_me;
  if p_day < v_last then raise exception 'You''ve already done a newer check.' using errcode = 'LV001'; end if;
  if not exists (select 1 from public.daily_checks where user_id = v_me and day >= p_day) then
    insert into public.daily_checks (user_id, day, correct) values (v_me, p_day, p_right) on conflict do nothing;
    get diagnostics v_new = row_count;
  end if;
  if coalesce(v_new, 0) = 0 then return jsonb_build_object('already', true); end if;
  select to_jsonb(a) into v_profile from public.award_xp(p_amount => 5 + 5 * p_right, p_source => 'daily-check') a;
  return jsonb_build_object('already', false, 'profile', v_profile);
end $$;

-- 9. Who can run what: the app's functions are for signed-in people, the helpers for nobody
do $$
declare
  f record;
  app text[] := array['league_room','friends_today','nudge','start_friend_streak','end_friend_streak','profile_look','save_look','finish_daily_check'];
begin
  for f in select p.oid::regprocedure as sig, p.proname as name from pg_proc p
           where p.pronamespace = 'public'::regnamespace and p.prokind = 'f'
             and p.proname = any (app || array['lev_xp_between','lev_today','lev_monday','lev_me','lev_mutual','lev_limit','lev_zone','lev_seat',
                                               'lev_places','lev_league_roll','lev_streak_day','lev_on_active','lev_person']) loop
    execute format('revoke all on function %s from public, anon, authenticated', f.sig);
    if f.name = any (app) then execute format('grant execute on function %s to authenticated', f.sig); end if;
  end loop;
end $$;

commit;

-- Tell the API about the new functions right away
notify pgrst, 'reload schema';
