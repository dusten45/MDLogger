-- Installing this migration does not activate the cutover or remove any history.
create table public.game_epoch (
    singleton boolean primary key default true check (singleton),
    epoch text check (epoch = 'themes-1'),
    activated_at timestamptz,
    check ((epoch is null) = (activated_at is null))
);
alter table public.game_epoch enable row level security;
revoke all on public.game_epoch from public, anon, authenticated, service_role;
insert into public.game_epoch default values;

create function public.get_game_epoch() returns text
language sql stable security definer set search_path = ''
as $$ select epoch from public.game_epoch where singleton $$;
revoke all on function public.get_game_epoch() from public, anon;
grant execute on function public.get_game_epoch() to authenticated;

-- Writers share a row lock through commit. The operator takes the exclusive
-- lock, waits for in-flight requests, then advances the epoch atomically.
create function public.check_game_epoch(expected text) returns void
language plpgsql security invoker set search_path = ''
as $$
declare current_epoch text;
begin
    select epoch into strict current_epoch from public.game_epoch where singleton for share;
    if current_epoch is distinct from expected then
        raise exception 'game epoch mismatch' using errcode = '22023';
    end if;
end
$$;
revoke all on function public.check_game_epoch(text) from public, anon, authenticated, service_role;

alter function public.apply_game_changes(integer, integer, jsonb) rename to apply_game_changes_v2;
revoke all on function public.apply_game_changes_v2(integer, integer, jsonb)
    from public, anon, authenticated, service_role;

create function public.apply_game_changes(sync_schema_version integer, payload_version integer,
    changes jsonb, p_epoch text default null) returns jsonb
language plpgsql security definer set search_path = ''
as $$
begin
    perform public.check_game_epoch(p_epoch);
    return public.apply_game_changes_v2(sync_schema_version, payload_version, changes);
end
$$;
revoke all on function public.apply_game_changes(integer, integer, jsonb, text) from public, anon;
grant execute on function public.apply_game_changes(integer, integer, jsonb, text) to authenticated;

-- The Edge function forwards the client's epoch. It must never stamp old requests.
revoke all on function analytics.ingest_guest_batch(uuid, uuid, text, integer, jsonb)
    from public, anon, authenticated, service_role;
alter function public.ingest_guest_batch(uuid, uuid, text, integer, jsonb) rename to ingest_guest_batch_v2;
revoke all on function public.ingest_guest_batch_v2(uuid, uuid, text, integer, jsonb)
    from public, anon, authenticated, service_role;
create function public.ingest_guest_batch(batch_id uuid, installation_id uuid, client_version text,
    payload_version integer, observations jsonb, p_epoch text default null) returns jsonb
language plpgsql security definer set search_path = ''
as $$
begin
    perform public.check_game_epoch(p_epoch);
    return public.ingest_guest_batch_v2(batch_id, installation_id, client_version, payload_version, observations);
end
$$;
revoke all on function public.ingest_guest_batch(uuid, uuid, text, integer, jsonb, text)
    from public, anon, authenticated;
grant execute on function public.ingest_guest_batch(uuid, uuid, text, integer, jsonb, text) to service_role;

-- Validate the final row, including partial updates and restores.
create function public.validate_theme_game() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
    if public.get_game_epoch() = 'themes-1' and new.deleted_at is null then
        if coalesce(new.my_deck, '') !~ '^[^[:space:]]+( [^[:space:]]+)*$'
            or coalesce(new.opp_deck, '') !~ '^[^[:space:]]+( [^[:space:]]+)*$'
            or to_char(new.played_at::timestamp, 'YYYY-MM-DD"T"HH24:MI:SS') is distinct from new.played_at then
            raise exception 'invalid deck or local time' using errcode = '22023';
        end if;
    end if;
    return new;
end
$$;
revoke all on function public.validate_theme_game() from public, anon, authenticated, service_role;
create trigger games_validate_themes before insert or update on public.games
    for each row execute function public.validate_theme_game();
-- Separate cache so old Gist data and validators cannot be replayed.
create table public.theme_catalog_cache (like public.deck_catalog_cache including all);
alter table public.theme_catalog_cache enable row level security;
revoke all on public.theme_catalog_cache from public, anon, authenticated, service_role;
grant select, insert, update on public.theme_catalog_cache to service_role;
notify pgrst, 'reload schema';
