-- Serialize the latest-game check with the existing registered write path
-- (0030). A stale confirmation must never fall through to a different game.
create function public.undo_latest_game(p_id uuid, p_change_version bigint, p_epoch text)
returns boolean
language plpgsql security definer set search_path = ''
as $$
declare
    owner_id uuid := auth.uid();
    latest_id uuid;
    latest_version bigint;
    response jsonb;
begin
    if owner_id is null then
        raise exception 'authentication required' using errcode = '28000';
    end if;
    if p_epoch is distinct from 'themes-1' then
        raise exception 'game epoch mismatch' using errcode = '22023';
    end if;
    perform public.check_game_epoch(p_epoch);
    perform pg_advisory_xact_lock(hashtextextended('game_changes:' || owner_id::text, 0));
    select id, change_version into latest_id, latest_version
    from public.games
    where user_id = owner_id and deleted_at is null
    order by played_at desc, id desc limit 1;
    if not found or latest_id is distinct from p_id or latest_version is distinct from p_change_version then
        return false;
    end if;

    response := public.apply_game_changes(1, 2, jsonb_build_array(jsonb_build_object(
        'op', 'delete', 'id', latest_id, 'expected_change_version', latest_version
    )), p_epoch);
    return response #>> '{results,0,status}' = 'applied';
end
$$;
revoke all on function public.undo_latest_game(uuid,bigint,text) from public, anon, service_role;
grant execute on function public.undo_latest_game(uuid,bigint,text) to authenticated;
notify pgrst, 'reload schema';
