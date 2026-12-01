-- Run only against a disposable database with migrations 0001 through 0033.
-- Simulate the verified PostgREST claims; this does not exercise JWT signatures or Auth.
begin;
create extension if not exists pgtap with schema extensions;
set local search_path = pg_catalog, extensions, public;
select plan(80);

select is((select count(*) from admin_records_private.allowlist), 0::bigint, 'migration registers no administrator');
select ok(not exists (
    select from pg_roles where rolname = 'mdlogger_admin_records_reader'
        and (rolcanlogin or rolbypassrls or rolsuper or rolcreaterole or rolcreatedb)
), 'reader has no login or elevated role attributes');
select is((select count(*) from pg_proc p where p.oid in (
        'public.admin_records_check_access()'::regprocedure,
        'public.admin_list_duel_observations(jsonb,integer,integer,boolean)'::regprocedure
    ) and p.prosecdef and p.proowner = 'mdlogger_admin_records_reader'::regrole
      and 'search_path=""' = any(p.proconfig)), 2::bigint, 'both public RPCs pin the search path and use the dedicated owner');
select ok(not has_schema_privilege('mdlogger_admin_records_reader', 'public', 'CREATE'), 'reader cannot create public objects');
select ok(not has_any_column_privilege('mdlogger_admin_records_reader', 'analytics.duel_observations', 'UPDATE, INSERT')
    and not has_table_privilege('mdlogger_admin_records_reader', 'analytics.duel_observations', 'DELETE')
    and not has_any_column_privilege('mdlogger_admin_records_reader', 'public.games', 'SELECT, UPDATE, INSERT')
    and not has_any_column_privilege('mdlogger_admin_records_reader', 'public.game_modes', 'UPDATE, INSERT'),
    'reader cannot access private games or write observations and seasons');
select ok(not has_column_privilege('mdlogger_admin_records_reader', 'analytics.duel_observations', 'source_game_id', 'SELECT')
    and not has_table_privilege('mdlogger_admin_records_reader', 'analytics.contributor_salt', 'SELECT')
    and not has_any_column_privilege('mdlogger_admin_records_reader', 'admin_records_private.query_audit', 'SELECT, UPDATE')
    and not has_any_column_privilege('mdlogger_admin_records_reader', 'admin_records_private.allowlist', 'INSERT, UPDATE'),
    'reader cannot view source IDs, salts or audits, or edit the allowlist');
select ok(not has_function_privilege('service_role', 'public.admin_records_check_access()', 'EXECUTE')
    and not has_function_privilege('service_role', 'public.admin_list_duel_observations(jsonb,integer,integer,boolean)', 'EXECUTE')
    and not has_schema_privilege('service_role', 'admin_records_private', 'USAGE'), 'service role gets no new access');

insert into admin_records_private.allowlist (admin_user_id, active)
values ('10000000-0000-4000-8000-000000000001', true);
select throws_ok($$insert into admin_records_private.allowlist (admin_user_id, active)
    values ('10000000-0000-4000-8000-000000000002', true)$$, '23505', null, 'only one administrator');
select throws_ok($$insert into admin_records_private.allowlist (singleton, admin_user_id)
    values (false, '10000000-0000-4000-8000-000000000002')$$, '23514', null, 'the other boolean cannot open a second slot');

insert into analytics.duel_observations (
    observation_id, source_game_id, contributor_key, played_at_local, timezone_offset_minutes,
    result, turn_order, my_deck, opp_deck, play_context_id, standing_kind, rank_tier_before,
    rank_division_before, rank_division_after, rating_before, rating_after,
    environment_version_id, source_kind, payload_version, quality_flags, withdrawn_at
) values
    ('20000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000001',
     'hidden-a', '2026-01-01T00:00:00', 840, 'win', 'first', 'Mirror', 'Mirror', 'historic',
     'rank', 'Gold', 3, 2, null, null, 'old-env', 'guest', 2, '{hidden-flag}', null),
    ('20000000-0000-4000-8000-000000000002', '30000000-0000-4000-8000-000000000002',
     'hidden-a', '2026-01-02T23:59:59', -720, 'lose', 'second', 'Mirror', 'Rival', 'historic',
     'rating', null, null, null, 1500, 1700, 'old-env', 'registered', 2, '{}', null),
    ('20000000-0000-4000-8000-000000000003', '30000000-0000-4000-8000-000000000003',
     'hidden-b', '2026-01-02T23:59:59', null, 'win', 'first', null, null, null,
     null, null, null, null, null, null, null, 'guest', 1, '{}', null),
    ('20000000-0000-4000-8000-000000000004', '30000000-0000-4000-8000-000000000004',
     null, '2026-01-02T15:00:00', 0, 'lose', 'first', 'Mirror', 'Mirror', 'historic',
     'rank', 'Gold', 3, 1, null, null, null, 'guest', 2, '{}', null),
    ('20000000-0000-4000-8000-000000000005', '30000000-0000-4000-8000-000000000005',
     'hidden-c', '2026-01-02T15:00:00', 0, 'win', 'first', 'Mirror', 'Mirror', 'historic',
     'rank', 'Gold', 3, 2, null, null, 'old-env', 'guest', 2, '{}', now()),
    ('20000000-0000-4000-8000-000000000006', '30000000-0000-4000-8000-000000000006',
     'hidden-outside', '2026-01-03T00:00:00', 840, 'win', 'first', 'Mirror', 'Mirror', 'historic',
     'rank', 'Gold', 3, 2, null, null, 'old-env', 'guest', 2, '{}', null),
    ('20000000-0000-4000-8000-000000000007', '30000000-0000-4000-8000-000000000007',
     'hidden-invalid', '2026-02-30T00:00:00', 0, 'win', 'first', 'Mirror', 'Mirror', 'historic',
     'rank', 'Gold', 3, 2, null, null, 'old-env', 'guest', 2, '{}', null);

create function pg_temp.viewer(
    extra jsonb default '{}', off integer default 0, sz integer default 100, newest boolean default true
) returns jsonb language sql as $$
    select public.admin_list_duel_observations(
        '{"start_date":"2026-01-01","end_date":"2026-01-02"}'::jsonb || extra, off, sz, newest
    );
$$;

set local role anon;
select throws_ok('select public.admin_records_check_access()', '42501', null, 'anon cannot preflight');
select throws_ok($$select public.admin_list_duel_observations('{}', 0, 10, true)$$, '42501', null, 'anon cannot list');
reset role;

set local role authenticated;
select throws_ok('select * from analytics.duel_observations', '42501', null, 'authenticated cannot read analytics directly');
select throws_ok('select * from admin_records_private.allowlist', '42501', null, 'authenticated cannot see the allowlist');
select throws_ok('select * from admin_records_private.query_audit', '42501', null, 'authenticated cannot see the audit');
select throws_ok('select public.admin_records_check_access()', '42501', 'Admin records access denied', 'missing claims denied');
set local request.jwt.claims = 'invalid-claims';
select throws_ok('select public.admin_records_check_access()', '42501', 'Admin records access denied', 'invalid claims fail without leaking their content');
set local request.jwt.claims = '{"sub":"10000000-0000-4000-8000-000000000002","role":"authenticated","aal":"aal2","user_metadata":{"is_admin":true,"sub":"10000000-0000-4000-8000-000000000001"}}';
select throws_ok('select public.admin_records_check_access()', '42501', 'Admin records access denied', 'ordinary session cannot preflight via metadata');
select throws_ok('select pg_temp.viewer()', '42501', 'Admin records access denied', 'ordinary session with aal2 cannot list');
set local request.jwt.claims = '{"sub":"10000000-0000-4000-8000-000000000001","role":"anon","aal":"aal2"}';
select throws_ok('select pg_temp.viewer()', '42501', 'Admin records access denied', 'JWT role must be authenticated');
set local request.jwt.claims = '{"sub":"10000000-0000-4000-8000-000000000001","role":"authenticated","aal":"aal2","is_anonymous":true}';
select throws_ok('select pg_temp.viewer()', '42501', 'Admin records access denied', 'anonymous Auth users cannot list');
set local request.jwt.claims = '{"sub":"not-a-uuid","role":"authenticated","aal":"aal2"}';
select throws_ok('select pg_temp.viewer()', '42501', 'Admin records access denied', 'malformed subject denied');
set local request.jwt.claims = '{"sub":"10000000-0000-4000-8000-000000000001","role":"authenticated","aal":"aal1"}';
select is(public.admin_records_check_access(), '{"allowed":true}'::jsonb, 'aal1 preflight returns only the allow signal');
select throws_ok($$select public.admin_list_duel_observations('[]', -1, 999, null)$$,
    '42501', 'Admin records access denied', 'aal1 is denied before request validation');
reset role;
select is((select count(*) from admin_records_private.query_audit), 0::bigint, 'denials and preflight are not successful query audits');

create temporary table viewer_outputs (label text primary key, body jsonb not null);
grant insert on viewer_outputs to authenticated;
set local role authenticated;
set local request.jwt.claims = '{"sub":"10000000-0000-4000-8000-000000000001","role":"authenticated","aal":"aal2"}';
select is(public.admin_records_check_access(), '{"allowed":true}'::jsonb, 'aal2 active admin allowed');

select throws_ok($$select pg_temp.viewer('[]')$$, '22023', null, 'only an object is accepted');
select throws_ok($$select pg_temp.viewer('{"start_date":"2026-1-01"}')$$, '22023', null, 'dates require zero-padded ISO format');
select throws_ok($$select pg_temp.viewer('{"end_date":"2026-02-30"}')$$, '22023', null, 'invalid calendar date rejected');
select throws_ok($$select pg_temp.viewer('{"end_date":"2025-12-31"}')$$, '22023', null, 'reversed dates rejected');
select throws_ok($$select pg_temp.viewer('{"end_date":"2026-07-02"}')$$, '22023', null, 'six months plus one day rejected');
select throws_ok($$select pg_temp.viewer('{"start_date":"2025-08-31","end_date":"2026-03-01"}')$$, '22023', null, 'first day past a shorter target month rejected');
select lives_ok($$select pg_temp.viewer('{"end_date":"2026-07-01"}')$$, 'six calendar months accepted');
select lives_ok($$select pg_temp.viewer('{"start_date":"2025-08-31","end_date":"2026-02-28"}')$$, 'six-month boundary clamps to the last day of a shorter month');
select throws_ok($$select pg_temp.viewer('{"sort":"result"}')$$, '22023', null, 'arbitrary sort/filter keys rejected');
select throws_ok($$select pg_temp.viewer('{"result":"not-an-enum"}')$$, '22023', null, 'invalid enum rejected');
select throws_ok($$select pg_temp.viewer('{"my_deck":true}')$$, '22023', null, 'text filters require string or null');
select throws_ok($$select pg_temp.viewer('{"rating_min":"1500"}')$$, '22023', null, 'numeric strings rejected');
select throws_ok($$select pg_temp.viewer('{"rating_min":null}')$$, '22023', null, 'present numeric bounds cannot be null');
select throws_ok($$select pg_temp.viewer('{"rating_max":1.5}')$$, '22023', null, 'fractions rejected');
select throws_ok($$select pg_temp.viewer('{"rank_level_min":2147483648}')$$, '22023', null, 'out-of-range numeric bound rejected');
select throws_ok($$select pg_temp.viewer('{"rank_level_min":4,"rank_level_max":3}')$$, '22023', null, 'inverted numeric bounds rejected');
select throws_ok($$select pg_temp.viewer(off => -1)$$, '22023', null, 'negative offset rejected');
select throws_ok($$select pg_temp.viewer(off => 10001)$$, '22023', null, 'offset over cap rejected');
select throws_ok($$select pg_temp.viewer(sz => 0)$$, '22023', null, 'zero page size rejected');
select throws_ok($$select pg_temp.viewer(sz => 101)$$, '22023', null, 'page size over cap rejected');
select throws_ok($$select pg_temp.viewer(newest => null)$$, '22023', null, 'sort must be explicit');

insert into viewer_outputs values
    ('default', pg_temp.viewer(sz => 2)),
    ('oldest', pg_temp.viewer(off => 2, sz => 2, newest => false)),
    ('past-page', pg_temp.viewer(off => 10000)),
    ('no-decks', pg_temp.viewer('{"my_deck":null,"opponent_deck":null}')),
    ('private-lookups', pg_temp.viewer('{"my_deck":"synthetic@example.invalid","opponent_deck":null,"source_kind":"guest","rating_min":1.0}')),
    ('same-lookups', pg_temp.viewer('{"rating_min":1,"source_kind":"guest","opponent_deck":null,"my_deck":"synthetic@example.invalid"}')),
    ('exact-rank', pg_temp.viewer('{"rank_tier":"Gold","rank_level_min":3,"rank_level_max":3,"play_context_id":"historic","standing_kind":"rank","environment_version":"old-env","source_kind":"guest","result":"win","turn_order":"first","opponent_deck":"Mirror"}')),
    ('exact-rating', pg_temp.viewer('{"rating_min":1500,"rating_max":1500}')),
    ('not-post-rank', pg_temp.viewer('{"rank_level_min":2,"rank_level_max":2}')),
    ('not-post-rating', pg_temp.viewer('{"rating_min":1700}')),
    ('not-calendar', pg_temp.viewer('{"start_date":"2026-02-01","end_date":"2026-03-01"}'));
reset role;

select is((select body -> 'summary' from viewer_outputs where label = 'default'),
    '{"total":4,"contributors":2,"wins":2,"losses":2,"unknown_results":0,"first_games":3,"second_games":1,"missing_turn_order":0,"missing_my_deck":1,"missing_opponent_deck":1,"missing_context":1,"missing_environment":2,"missing_timezone":1,"withdrawn":1,"max_contributor_games":2}'::jsonb,
    'summary uses all matching active local dates, with independent withdrawal count and null-key exclusion');
select is((select body -> 'rows' -> 0 ->> 'observation_id' from viewer_outputs where label = 'default'),
    '20000000-0000-4000-8000-000000000003', 'newest-first breaks equal local timestamps by descending UUID');
select is((select body -> 'has_more' from viewer_outputs where label = 'default'), 'true'::jsonb, 'has_more detects one extra row');
select is((select body -> 'rows' -> 0 ->> 'observation_id' from viewer_outputs where label = 'oldest'),
    '20000000-0000-4000-8000-000000000002', 'oldest-first offset and ascending UUID tiebreaker');
select is((select body -> 'has_more' from viewer_outputs where label = 'oldest'), 'false'::jsonb, 'exact page end has no further page');
select is((select body -> 'rows' from viewer_outputs where label = 'past-page'), '[]'::jsonb, 'offset at cap returns an empty page');
select is((select body -> 'summary' -> 'total' from viewer_outputs where label = 'no-decks'), '1'::jsonb, 'explicit null exact filter selects missing values');
select is((select body -> 'matchups' from viewer_outputs where label = 'private-lookups'), '[]'::jsonb, 'empty population returns no matchups');
select is((select body -> 'summary' -> 'total' from viewer_outputs where label = 'exact-rank'), '1'::jsonb, 'exact filters combine and rank division is inclusive');
select is((select body -> 'summary' -> 'withdrawn' from viewer_outputs where label = 'exact-rank'), '1'::jsonb, 'matching withdrawn rows count but do not contribute to active sample');
select is((select body -> 'summary' -> 'withdrawn' from viewer_outputs where label = 'exact-rating'), '0'::jsonb, 'withdrawn count is filtered');
select is((select body -> 'summary' -> 'total' from viewer_outputs where label = 'exact-rating'), '1'::jsonb, 'rating filter uses inclusive pre-play rating');
select is((select body -> 'summary' -> 'total' from viewer_outputs where label = 'not-post-rank'), '0'::jsonb, 'rank filter does not use the after value');
select is((select body -> 'summary' -> 'total' from viewer_outputs where label = 'not-post-rating'), '0'::jsonb, 'rating filter does not use the after value');
select is((select body -> 'summary' -> 'total' from viewer_outputs where label = 'not-calendar'), '0'::jsonb, 'invalid stored calendar date is skipped without a cast');
select is((select array_agg(k order by k) from viewer_outputs v,
        lateral jsonb_object_keys(v.body -> 'rows' -> 0) as keys(k) where v.label = 'exact-rank'), array[
    'client_version', 'deck_catalog_version_id', 'end_reason', 'environment_version_id', 'event_id',
    'event_points_after', 'event_points_before', 'event_stage_id', 'my_deck', 'observation_id',
    'opponent_deck', 'payload_version', 'play_context_id', 'played_at_local', 'rank_division_after',
    'rank_division_before', 'rank_tier_after', 'rank_tier_before', 'rating_after', 'rating_before',
    'result', 'server_received_at', 'source_kind', 'standing_kind', 'timezone_offset_minutes', 'turn_order', 'turns'
], 'only explicitly approved row keys, no raw provenance or contributor key');
select is((select g from viewer_outputs v, lateral jsonb_array_elements(v.body -> 'matchups') elem(g)
    where v.label = 'default' and g ->> 'grouping' = 'matchup' and g ->> 'my_deck' = 'Mirror' and g ->> 'opponent_deck' = 'Mirror'),
    '{"grouping":"matchup","my_deck":"Mirror","opponent_deck":"Mirror","turn_order":"first","games":2,"wins":1,"losses":1,"contributors":1,"max_contributor_games":1}'::jsonb,
    'mirror and null contributors count as games but null is not a contributor');
select is((select g from viewer_outputs v, lateral jsonb_array_elements(v.body -> 'matchups') elem(g)
    where v.label = 'default' and g ->> 'grouping' = 'my_deck' and g ->> 'my_deck' = 'Mirror'),
    '{"grouping":"my_deck","my_deck":"Mirror","opponent_deck":null,"turn_order":null,"games":3,"wins":1,"losses":2,"contributors":1,"max_contributor_games":2}'::jsonb,
    'my-deck groups aggregate across turn order, opponent, and pages');

select ok(exists (select from admin_records_private.query_audit a
    join viewer_outputs v on a.request_id = (v.body ->> 'request_id')::uuid
    where v.label = 'default' and a.admin_user_id = '10000000-0000-4000-8000-000000000001'
        and a.succeeded and a.matched_count = 4 and a.returned_count = 2
        and a.operation = 'list_duel_observations' and a.page_offset = 0 and a.page_size = 2 and a.newest_first),
    'success audit is joined via request ID and records query and page counts');
select is((select a.safe_filters from admin_records_private.query_audit a join viewer_outputs v
    on a.request_id = (v.body ->> 'request_id')::uuid where v.label = 'private-lookups'),
    '{"start_date":"2026-01-01","end_date":"2026-01-02","my_deck":"exact","opponent_deck":null,"source_kind":"guest","rating_min":1}'::jsonb,
    'audit masks sensitive text and preserves safe filters and missing semantics');
select is((select count(distinct a.filter_sha256) from admin_records_private.query_audit a join viewer_outputs v
    on a.request_id = (v.body ->> 'request_id')::uuid where v.label in ('private-lookups', 'same-lookups')),
    1::bigint, 'hash ignores object key order and equivalent integer formatting');

-- Tie-heavy groups: different deck names, same game count, one higher volume.
insert into analytics.duel_observations (source_game_id, played_at_local, result, turn_order,
    my_deck, opp_deck, payload_version, source_kind)
select gen_random_uuid(), '2026-04-01T00:00:00', case when n <= 30 then 'win' else 'lose' end, 'first',
    case when n <= 30 then 'deck-' || lpad(n::text, 2, '0') else 'z-deck' end,
    case when n <= 30 then 'opp-' || lpad(n::text, 2, '0') else 'z-opp' end, 2, 'guest'
from generate_series(1, 32) t(n);

set local role authenticated;
insert into viewer_outputs values ('top', pg_temp.viewer('{"start_date":"2026-04-01","end_date":"2026-04-01"}'));
reset role;
select is((select jsonb_array_length(body -> 'matchups') from viewer_outputs where label = 'top'), 75, 'top groups cap is 25 per grouping');
select is((select body -> 'matchups' -> 0 ->> 'my_deck' from viewer_outputs where label = 'top'), 'z-deck', 'top group selected by games, not win rate');
select is((select body -> 'matchups' -> 24 ->> 'my_deck' from viewer_outputs where label = 'top'), 'deck-24', 'group cutoff uses stable deck name tiebreaker');

insert into analytics.duel_observations (source_game_id, played_at_local, result, turn_order, payload_version, source_kind)
values (gen_random_uuid(), '2011-12-30T00:00:00', 'win', 'first', 2, 'guest');
set local role authenticated;
set local timezone = 'Pacific/Apia';
select is(pg_temp.viewer('{"start_date":"2011-12-30","end_date":"2011-12-30"}') -> 'summary' -> 'total',
    '1'::jsonb, 'local date keys ignore the session time zone and its skipped days');
reset timezone;
reset role;

insert into analytics.duel_observations (source_game_id, played_at_local, result, turn_order, payload_version, source_kind)
select gen_random_uuid(), '2026-05-01T00:00:00', 'win', 'first', 2, 'guest'
from generate_series(1, 20001);
set local role authenticated;
select throws_ok($$select pg_temp.viewer('{"start_date":"2026-05-01","end_date":"2026-05-01","my_deck":"nonmatching"}')$$,
    '54000', 'Too many admin records candidates; narrow the date range', 'scan aborts above the date candidate cap before optional filters');
reset role;

insert into analytics.duel_observations (source_game_id, played_at_local, result, turn_order, payload_version, source_kind, end_reason)
select gen_random_uuid(), '2026-06-01T00:00:00', 'win', 'first', 2, 'guest', repeat('x', 800000)
from generate_series(1, 3);
insert into analytics.duel_observations (source_game_id, played_at_local, result, turn_order, payload_version, source_kind, my_deck)
values (gen_random_uuid(), '2026-06-02T00:00:00', 'win', 'first', 2, 'guest', repeat('x', 8388609));
set local role authenticated;
select throws_ok($$select pg_temp.viewer('{"start_date":"2026-06-01","end_date":"2026-06-01"}')$$,
    '54000', 'Admin records response too large; narrow the date range or page size', 'serialized responses above the byte cap fail before auditing');
select is(pg_temp.viewer('{"start_date":"2026-06-01","end_date":"2026-06-01"}', sz => 1) -> 'summary' -> 'total',
    '3'::jsonb, 'narrower page returns the full summary when the response fits');
select throws_ok($$select pg_temp.viewer('{"start_date":"2026-06-02","end_date":"2026-06-02","result":"lose"}')$$,
    '54000', 'Admin records candidate text is too large; narrow the date range', 'candidate text cap applies before optional filters');
reset role;

create function pg_temp.skip_audit() returns trigger language plpgsql as $$
begin
    return null;
end;
$$;
create trigger skip_audit before insert on admin_records_private.query_audit
for each row execute function pg_temp.skip_audit();
set local role authenticated;
select throws_ok('select pg_temp.viewer()', 'P0001', 'Admin records audit unavailable', 'skipped audit insert fails closed');
reset role;
drop trigger skip_audit on admin_records_private.query_audit;

revoke insert (request_id) on admin_records_private.query_audit from mdlogger_admin_records_reader;
set local role authenticated;
select throws_ok('select pg_temp.viewer()', 'P0001', 'Admin records audit unavailable', 'audit permission failure fails closed');
reset role;
select is((select count(*) from admin_records_private.query_audit), 16::bigint, 'only successful lists create audit rows');

update admin_records_private.allowlist set active = false;
set local role authenticated;
select throws_ok('select public.admin_records_check_access()', '42501', 'Admin records access denied', 'deactivated JWT subject cannot preflight');
select throws_ok('select pg_temp.viewer()', '42501', 'Admin records access denied', 'deactivation takes effect for the same MFA session');
reset role;

select * from finish();
rollback;
