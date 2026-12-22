-- Only a disposable, network-isolated instance may be provisioned with this marker.
-- Test the post-cutover state directly. Never invoke the operator cutover script.
begin;
do $$
begin
    if coalesce(current_setting('mdlogger.test_run', true), '') !~ '^[0-9a-f]{32}$'
        or exists (select from auth.users) or exists (select from public.games)
        or exists (select from analytics.duel_observations)
        or exists (select from public.game_create_receipts)
        or public.get_game_epoch() is not null then
        raise exception 'requires a fresh isolated test instance';
    end if;
end
$$;
create extension if not exists pgtap with schema extensions;
set local search_path = pg_catalog, extensions, public;
select plan(20);
select ok(not has_function_privilege('anon', 'public.get_personal_analysis(text,text,text)', 'EXECUTE'),
    'no anonymous analysis');
select ok(not has_function_privilege('authenticated', 'public.apply_game_changes_v2(integer,integer,jsonb)', 'EXECUTE')
    and not has_function_privilege('service_role', 'public.ingest_guest_batch_v2(uuid,uuid,text,integer,jsonb)', 'EXECUTE'),
    'old implementations are private');
select throws_ok($q$select public.apply_game_changes(1,2,'[]','themes-1')$q$,
    '22023','game epoch mismatch','no new writes before the cutover');
update public.game_epoch set epoch='themes-1', activated_at=now() where singleton;
select throws_ok($q$select public.apply_game_changes(1,2,'[]')$q$,
    '22023','game epoch mismatch','old writes rejected before receipt lookup');
select throws_ok($q$select public.ingest_guest_batch(null,null,null,2,'[]')$q$,
    '22023','game epoch mismatch','old guest upload rejected');
select throws_ok($q$select public.get_personal_analysis('overview')$q$,
    '28000','authentication required','user id is required');

insert into auth.users(id) values ('10000000-0000-4000-8000-000000000001'), ('10000000-0000-4000-8000-000000000002');
insert into public.game_modes(id, display_name, standing_kind, play_context_id, is_active) values
    ('event-a','A','event_points','test_ctx_a',false),
    ('event-b','B','event_points','test_ctx_b',true),
    ('event-c','C','event_points','test_ctx_a',true),
    ('test-rating','R','rating','test_ctx_r',true);
insert into public.games(id,user_id,played_at,result,turn_order,my_deck,opp_deck,turns,note,
                         standing_kind,play_context_id,payload_version)
select ('20000000-0000-4000-8000-'||lpad(i::text,12,'0'))::uuid,
    '10000000-0000-4000-8000-000000000001'::uuid, '2026-12-01T12:00:00',
    case substr('WWWLLWLWLWWW',i,1) when 'W' then 'win' else 'lose' end,
    case when i%2=1 then 'first' else 'second' end,
    case when i%2=1 then '낙인 드래곤테일' else '야미' end,'비공개',
    case when i<=2 then 5 else 2 end,'hidden memo','event_points','test_ctx_a',2
from generate_series(12,1,-1) i;
insert into public.games(id,user_id,played_at,result,turn_order,my_deck,opp_deck,payload_version,deleted_at)
values ('20000000-0000-4000-8000-000000000013','10000000-0000-4000-8000-000000000001',
    '2026-12-01T12:00:00','lose','first','기타','기타',2,now()),
    ('20000000-0000-4000-8000-000000000014','10000000-0000-4000-8000-000000000002',
    '2026-12-01T12:00:00','lose','second','기타','기타',2,null);

set local role authenticated;
set local request.jwt.claim.sub = '10000000-0000-4000-8000-000000000001';
select is(public.get_personal_analysis('overview')->>'outcomes','WWWLLWLWLWWW','UUID tie order, own live games only');
select is(public.get_personal_analysis('overview')->'summary',
    '{"games":12,"wins":8,"first_games":6,"first_wins":3,"second_games":6,"second_wins":5,"turns_sum":30,"turns_count":12}'::jsonb,
    'common overview fixture');
select is(public.get_personal_analysis('overview')->>'snapshot_version','13','deleted games advance the snapshot');
select ok(public.get_personal_analysis('overview')::text !~ 'hidden memo|10000000-|20000000-|user_id|email|note',
    'analysis includes no notes or identifiers');
select is(jsonb_array_length(public.get_personal_analysis('decks','event-a')->'pairs'),2,'aggregate actual pairs');
select is(public.get_personal_analysis('seasons','event-a','event-b')#>>'{b,summary,games}','0','empty event');
select is(jsonb_array_length(public.get_personal_analysis('seasons','event-a','event-b')#>'{a,top_my}'),2,
    'all tied decks of an inactive event');
select throws_ok($q$select public.get_personal_analysis('seasons','event-a','event-c')$q$,
    '22023','incompatible seasons','duplicate context is rejected');
select throws_ok($q$select public.get_personal_analysis('seasons','event-a','test-rating')$q$,
    '22023','incompatible seasons','mixed kinds are rejected');
select throws_ok($q$select public.get_personal_analysis('overview','missing')$q$,
    '22023','invalid mode','missing context is not all modes');
select throws_ok($q$select public.get_personal_analysis('seasons','event-a')$q$,
    '22023','invalid analysis selection','both IDs are required');
set local request.jwt.claim.sub = '10000000-0000-4000-8000-000000000002';
select is(public.get_personal_analysis('overview')->>'outcomes','L','second account cannot see the first');
select is(public.apply_game_changes(1,2,'[{
    "op":"create","id":"20000000-0000-4000-8000-000000000015",
    "request_id":"30000000-0000-4000-8000-000000000001",
    "payload":{"played_at":"2026-12-01T12:00:01","result":"win","turn_order":"first",
        "standing_kind":"event_points","play_context_id":"test_ctx_b","my_deck":"낙인 드래곤테일","opp_deck":"기타"}
}]','themes-1')#>>'{results,0,status}','applied','new registered writes are accepted');
reset role;
set local role service_role;
select is(public.ingest_guest_batch(gen_random_uuid(),gen_random_uuid(),'test',2,'[{
    "op":"upsert","sync_id":"40000000-0000-4000-8000-000000000001",
    "played_at_local":"2026-12-01T12:00:02","result":"lose","turn_order":"second",
    "standing_kind":"event_points","play_context_id":"test_ctx_b","my_deck":"기타","opp_deck":"비공개"
}]','themes-1')->>'accepted','1','new guest writes are accepted');
reset role;
select * from finish();
rollback;
