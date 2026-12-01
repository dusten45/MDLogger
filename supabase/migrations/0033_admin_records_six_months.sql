-- Change only the date guard in the deployed 0032 RPC. Its owner, grants,
-- security settings, and candidate/response limits must remain unchanged.
grant mdlogger_admin_records_reader to current_user with inherit true;

do $migration$
declare
    rpc_definition text := pg_catalog.pg_get_functiondef(
        'public.admin_list_duel_observations(jsonb,integer,integer,boolean)'::regprocedure
    );
    old_guard constant text := $old$if date_to - date_from not between 0 and 91 then
        raise exception using errcode = '22023', message = 'Admin records dates must span 1 to 92 days';$old$;
    new_guard constant text := $new$if date_to < date_from or date_to > (date_from + interval '6 months')::date then
        raise exception using errcode = '22023', message = 'Admin records end date must be within 6 months of the start date';$new$;
begin
    if pg_catalog.length(rpc_definition) - pg_catalog.length(pg_catalog.replace(rpc_definition, old_guard, ''))
        <> pg_catalog.length(old_guard)
    then
        raise exception 'Unexpected admin records date guard; refusing to replace the RPC';
    end if;
    execute pg_catalog.replace(rpc_definition, old_guard, new_guard);
end;
$migration$;

revoke mdlogger_admin_records_reader from current_user;
