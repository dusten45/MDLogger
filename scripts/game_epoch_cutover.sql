-- Operator only, never part of migrations, application startup, seeds or tests.
-- Requires separate approval for ALL accounts and ALL guest observations.
-- Verify the target, backup, privileges, dependencies and deployed write gates first.
-- The operator supplies mdlogger.approved_system_identifier, mdlogger.approved_database
-- and mdlogger.approved_scope in this session after independently checking the target.
begin;
set local lock_timeout = '10s';
do $$
declare active text;
begin
    if nullif(current_setting('mdlogger.test_run', true), '') is not null
       or current_setting('mdlogger.approved_database', true) is distinct from current_database()::text
       or current_setting('mdlogger.approved_scope', true) is distinct from 'themes-1:all-accounts-and-guests'
       or current_setting('mdlogger.approved_system_identifier', true) is distinct from
           (select system_identifier::text from pg_catalog.pg_control_system()) then
        raise exception 'unverified game cutover target or scope';
    end if;
    select epoch into strict active from public.game_epoch where singleton for update;
    if active = 'themes-1' then return; end if;
    if active is not null then raise exception 'unexpected game epoch'; end if;
    lock table public.games, public.game_create_receipts, analytics.duel_observations,
        analytics.ingestion_batches, analytics.rejected_observations in share row exclusive mode;
    delete from public.game_create_receipts;
    delete from public.games;
    delete from analytics.duel_observations;
    delete from analytics.rejected_observations;
    delete from analytics.ingestion_batches;
    update public.game_epoch set epoch = 'themes-1', activated_at = clock_timestamp() where singleton;
end
$$;
commit;
