-- Run against the disposable local database. All fixtures and role changes roll back.
begin;
create extension if not exists pgtap with schema extensions;
set local search_path = pg_catalog, extensions, public;
select plan(31);

select ok((select relrowsecurity from pg_class where oid = 'public.game_mode_monthly_rollovers'::regclass),
    'the rollover ledger uses row level security');
select ok(not exists (
    select from (values ('anon'), ('authenticated')) as clients(role_name)
    where has_function_privilege(role_name, 'public.rollover_monthly_game_modes(date,boolean,boolean)', 'EXECUTE')
        or has_any_column_privilege(role_name, 'public.game_mode_monthly_rollovers', 'SELECT, INSERT, UPDATE')
        or has_table_privilege(role_name, 'public.game_mode_monthly_rollovers', 'DELETE, TRUNCATE')
), 'client roles cannot execute the RPC or read or write the ledger');
select ok(has_function_privilege('service_role', 'public.rollover_monthly_game_modes(date,boolean,boolean)', 'EXECUTE')
    and has_table_privilege('service_role', 'public.game_mode_monthly_rollovers', 'SELECT')
    and not has_table_privilege('service_role', 'public.game_mode_monthly_rollovers', 'INSERT, UPDATE, DELETE, TRUNCATE'),
    'the service role can execute the RPC and inspect the ledger');
select ok(not exists (
    select from pg_roles r cross join (values ('public.game_modes'), ('public.game_mode_monthly_rollovers')) t(rel)
    where r.rolname = 'mdlogger_admin_records_reader' and (
        has_any_column_privilege(r.rolname, rel, 'INSERT, UPDATE') or has_table_privilege(r.rolname, rel, 'DELETE, TRUNCATE')
    )
), 'the admin records reader has no write access to either table');
select is((select count(*) from cron.job where jobname = 'mdlogger-monthly-game-modes-rollover' and active
    and schedule = '0 0 * * *' and command = 'select public.rollover_monthly_game_modes();'), 1::bigint,
    'one active daily cron job invokes the RPC with default arguments');

set local role service_role;
select throws_ok($$select public.rollover_monthly_game_modes('2026-12-05')$$, '42501', 'admin role required',
    'a role-switched connection without JWT claims cannot use the internal caller path');
set local request.jwt.claims = '{"role":"authenticated"}';
select throws_ok($$select public.rollover_monthly_game_modes('2026-12-05')$$, '42501', 'admin role required',
    'the RPC rejects a non-service JWT role even with execute privilege');
reset role;
set local request.jwt.claims = '{}';

delete from public.game_mode_monthly_rollovers;
delete from public.game_modes;
insert into public.game_modes (id, standing_kind, display_name, play_context_id) values
    ('rank-2026-10', 'rank', '10월 랭크', 'rank_2026_10'),
    ('rating-2026-10', 'rating', '10월 레이팅', 'rating_2026_10'),
    ('rank-2026-00', 'rank', '수동 랭크', 'custom_rank'),
    ('rank-2026-09', 'event_points', '이벤트', 'event_context'),
    ('rank-2027-02', 'rank', '2월 랭크', 'rank_2027_02');
create temporary table untouched_modes as
    select * from public.game_modes where id in ('rank-2026-00', 'rank-2026-09', 'rank-2027-02');

-- A missed November is never synthesized. This also sets up December for the January boundary.
set local role service_role;
set local request.jwt.claims = '{"role":"service_role"}';
select is(public.rollover_monthly_game_modes('2026-12-05'), '{
    "reference_date":"2026-12-05", "season_month":"2026-12-01", "season_label":"26.12",
    "activated":["rank-2026-12","rating-2026-12"], "deactivated":["rank-2026-10","rating-2026-10"],
    "skipped_activation":false, "skipped_deactivation":false
}'::jsonb, 'a service-role catch-up activates December and retires October');
reset role;
set local request.jwt.claims = '{}';
select results_eq($$select id, is_active from public.game_modes where id in
    ('rank-2026-10','rating-2026-10','rank-2026-11','rating-2026-11','rank-2026-12','rating-2026-12') order by id$$,
    $$values ('rank-2026-10',false), ('rank-2026-12',true), ('rating-2026-10',false), ('rating-2026-12',true)$$,
    'only the target month is created and the older month is inactive');

select is(public.rollover_monthly_game_modes('2027-01-01'), '{
    "reference_date":"2027-01-01", "season_month":"2027-01-01", "season_label":"27.01",
    "activated":["rank-2027-01","rating-2027-01"], "deactivated":[],
    "skipped_activation":false, "skipped_deactivation":true
}'::jsonb, 'an internal day-one run reports both canonical IDs and postpones retirement');
select results_eq($$select id, standing_kind, display_name, play_context_id, sort_order, is_active, season_label
    from public.game_modes where id in ('rank-2027-01', 'rating-2027-01') order by id$$,
    $$values ('rank-2027-01','rank','27.01 랭크','rank_2027_01',0,true,'27.01'),
             ('rating-2027-01','rating','27.01 레이팅','rating_2027_01',1,true,'27.01')$$,
    'January modes have the canonical Korean labels, contexts and sort order');
select ok((select bool_and(public.game_mode_context_valid(kind || season, kind))
    from (values ('rank'), ('rating')) k(kind) cross join (values ('_2026_12'), ('_2027_01')) s(season)),
    'December and January contexts are valid on day one');
select results_eq($$select * from public.game_modes where id in (select id from untouched_modes) order by id$$,
    $$select * from untouched_modes order by id$$, 'day one preserves the event, non-monthly ID and future mode');
select ok((select activated_at is not null and previous_deactivated_at is null
    from public.game_mode_monthly_rollovers where season_month = '2027-01-01'), 'only activation is recorded on day one');

select is(public.rollover_monthly_game_modes('2027-01-02'), '{
    "reference_date":"2027-01-02", "season_month":"2027-01-01", "season_label":"27.01",
    "activated":[], "deactivated":["rank-2026-12","rating-2026-12"],
    "skipped_activation":true, "skipped_deactivation":false
}'::jsonb, 'day two retires both December IDs in order');
select ok((select bool_and(not public.game_mode_context_valid(kind || '_2026_12', kind)
    and public.game_mode_context_valid(kind || '_2027_01', kind)) from (values ('rank'), ('rating')) k(kind)),
    'only January contexts remain valid on day two');
select results_eq($$select * from public.game_modes where id in (select id from untouched_modes) order by id$$,
    $$select * from untouched_modes order by id$$, 'day two preserves the event, non-monthly ID and future mode');
select ok((select activated_at is not null and previous_deactivated_at is not null
    from public.game_mode_monthly_rollovers where season_month = '2027-01-01'), 'both steps are recorded on day two');

update public.game_modes set is_active = false, display_name = '관리자 수정' where id = 'rank-2027-01';
update public.game_modes set is_active = true where id = 'rank-2026-12';
select is(public.rollover_monthly_game_modes('2027-01-03'), '{
    "reference_date":"2027-01-03", "season_month":"2027-01-01", "season_label":"27.01",
    "activated":[], "deactivated":[], "skipped_activation":true, "skipped_deactivation":true
}'::jsonb, 'day three skips both completed steps');
select ok((select not is_active and display_name = '관리자 수정' from public.game_modes where id = 'rank-2027-01')
    and (select is_active from public.game_modes where id = 'rank-2026-12'), 'day three preserves manual edits');

-- February already has an active rank. Its pre-created rating needs activation only.
update public.game_modes set updated_at = '2026-12-15 00:00:00+00' where id = 'rank-2027-02';
insert into public.game_modes (id, standing_kind, display_name, play_context_id, sort_order, is_active, season_label)
values ('rating-2027-02', 'rating', '맞춤 레이팅', 'custom_rating', 8, false, '맞춤');
select is(public.rollover_monthly_game_modes('2027-02-01', p_deactivate_previous => true), '{
    "reference_date":"2027-02-01", "season_month":"2027-02-01", "season_label":"27.02",
    "activated":["rating-2027-02"], "deactivated":["rank-2026-12","rating-2027-01"],
    "skipped_activation":false, "skipped_deactivation":false
}'::jsonb, 'explicit retirement on day one reports only changed IDs');
select ok((select display_name = '2월 랭크' and updated_at = '2026-12-15 00:00:00+00'::timestamptz
    from public.game_modes where id = 'rank-2027-02'), 'the active target is left untouched');
select ok((select is_active and display_name = '맞춤 레이팅' and play_context_id = 'custom_rating'
    and sort_order = 8 and season_label = '맞춤' from public.game_modes where id = 'rating-2027-02'),
    'activating a pre-created inactive mode preserves all custom fields');

update public.game_modes set is_active = true where id = 'rank-2027-01';
update public.game_modes set standing_kind = 'rank', is_active = false where id = 'rating-2027-02';
select is(public.rollover_monthly_game_modes('2027-02-02', p_force => true), '{
    "reference_date":"2027-02-02", "season_month":"2027-02-01", "season_label":"27.02",
    "activated":["rank-2027-02","rating-2027-02"], "deactivated":["rank-2027-01"],
    "skipped_activation":false, "skipped_deactivation":false
}'::jsonb, 'forcing a completed month restores both targets and reruns retirement');
select results_eq($$select id, standing_kind, display_name, play_context_id, sort_order, is_active, season_label
    from public.game_modes where id in ('rank-2027-02', 'rating-2027-02') order by id$$,
    $$values ('rank-2027-02','rank','27.02 랭크','rank_2027_02',0,true,'27.02'),
             ('rating-2027-02','rating','27.02 레이팅','rating_2027_02',1,true,'27.02')$$,
    'force restores every canonical field');
select ok((select not is_active from public.game_modes where id = 'rank-2027-01'), 'force retires the reactivated older mode');

select is(public.rollover_monthly_game_modes('2027-03-02', p_deactivate_previous => false), '{
    "reference_date":"2027-03-02", "season_month":"2027-03-01", "season_label":"27.03",
    "activated":["rank-2027-03","rating-2027-03"], "deactivated":[],
    "skipped_activation":false, "skipped_deactivation":true
}'::jsonb, 'explicitly postponing retirement overrides the day-two default');
select ok((select previous_deactivated_at is null from public.game_mode_monthly_rollovers where season_month = '2027-03-01')
    and public.game_mode_context_valid('rank_2027_02', 'rank') and public.game_mode_context_valid('rating_2027_02', 'rating'),
    'postponing retirement keeps both previous modes usable and leaves retirement pending');

-- An administrator can use a canonical-looking target ID for an event.
insert into public.game_modes (id, standing_kind, display_name, is_active)
values ('rank-2027-04', 'event_points', '4월 이벤트', false);
select is(public.rollover_monthly_game_modes('2027-04-01') -> 'activated', '["rating-2027-04"]'::jsonb,
    'activation skips a target ID occupied by an event');
select is(public.rollover_monthly_game_modes('2027-04-01', p_force => true) -> 'activated', '["rating-2027-04"]'::jsonb,
    'force also skips a target ID occupied by an event');
select ok((select standing_kind = 'event_points' and display_name = '4월 이벤트' and not is_active
    from public.game_modes where id = 'rank-2027-04'), 'the event survives ordinary and forced activation');

select * from finish();
rollback;
