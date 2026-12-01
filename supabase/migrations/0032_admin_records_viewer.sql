-- Apply as the trusted migration owner. No administrator is registered by default.
create role mdlogger_admin_records_reader
    nologin noinherit nosuperuser nocreatedb nocreaterole noreplication nobypassrls;

create schema admin_records_private;
revoke all on schema admin_records_private from public, anon, authenticated, service_role;
grant usage on schema admin_records_private, analytics to mdlogger_admin_records_reader;

create table admin_records_private.allowlist (
    singleton boolean primary key default true check (singleton),
    admin_user_id uuid not null,
    active boolean not null default false
);

create table admin_records_private.query_audit (
    request_id uuid primary key,
    queried_at timestamptz not null default pg_catalog.clock_timestamp(),
    admin_user_id uuid not null,
    operation text not null default 'list_duel_observations'
        check (operation = 'list_duel_observations'),
    filter_sha256 bytea not null check (pg_catalog.octet_length(filter_sha256) = 32),
    safe_filters jsonb not null,
    page_offset integer not null,
    page_size integer not null,
    newest_first boolean not null,
    matched_count bigint not null,
    returned_count integer not null,
    succeeded boolean not null default true check (succeeded)
);

revoke all on admin_records_private.allowlist, admin_records_private.query_audit
    from public, anon, authenticated, service_role;
alter table admin_records_private.allowlist enable row level security;
alter table admin_records_private.query_audit enable row level security;

grant select (admin_user_id, active) on admin_records_private.allowlist
    to mdlogger_admin_records_reader;
create policy admin_records_allowlist_read on admin_records_private.allowlist
    for select to mdlogger_admin_records_reader using (active);

grant insert (
    request_id, admin_user_id, filter_sha256, safe_filters,
    page_offset, page_size, newest_first, matched_count, returned_count
) on admin_records_private.query_audit to mdlogger_admin_records_reader;
create policy admin_records_audit_append on admin_records_private.query_audit
    for insert to mdlogger_admin_records_reader with check (true);

-- Count matching withdrawals separately; none are eligible for rows or groups.
grant select (
    observation_id, contributor_key, played_at_local, timezone_offset_minutes,
    server_received_at, result, turn_order, my_deck, opp_deck, turns, end_reason,
    play_context_id, standing_kind, rank_tier_before, rank_tier_after,
    rank_division_before, rank_division_after, rating_before, rating_after,
    event_points_before, event_points_after, event_id, event_stage_id,
    environment_version_id, deck_catalog_version_id, client_version, payload_version,
    source_kind, withdrawn_at
) on analytics.duel_observations to mdlogger_admin_records_reader;
create policy admin_records_observations_read on analytics.duel_observations
    for select to mdlogger_admin_records_reader using (true);

-- The stored timestamp is wall-clock text. Do not cast observation values to dates:
-- old rows only have a shape check. The RPC supplies exact valid Gregorian date keys.
create index duel_observations_admin_local_date_idx on analytics.duel_observations
    ((pg_catalog.left(played_at_local, 10) collate pg_catalog."C"));

create function admin_records_private.require_admin(require_mfa boolean)
returns uuid
language plpgsql stable security invoker
set search_path = ''
as $$
declare
    claims jsonb;
    subject text;
    actor uuid;
begin
    -- PostgREST verifies the JWT signature and expiry before setting this GUC.
    -- Do not use legacy claim GUCs, request arguments, or user_metadata as identity.
    begin
        claims := nullif(pg_catalog.current_setting('request.jwt.claims', true), '')::jsonb;
    exception when invalid_text_representation then
        raise exception using errcode = '42501', message = 'Admin records access denied';
    end;
    subject := claims ->> 'sub';
    if (claims ->> 'role') is distinct from 'authenticated'
        or (claims ? 'is_anonymous' and (claims -> 'is_anonymous') is distinct from 'false'::jsonb)
        or not coalesce((claims ->> 'aal') = 'aal2'
            or (not require_mfa and (claims ->> 'aal') = 'aal1'), false)
        or not coalesce(subject ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', false)
    then
        raise exception using errcode = '42501', message = 'Admin records access denied';
    end if;

    actor := subject::uuid;
    if not exists (
        select 1 from admin_records_private.allowlist a
        where a.admin_user_id = actor and a.active
    ) then
        raise exception using errcode = '42501', message = 'Admin records access denied';
    end if;
    return actor;
end;
$$;

revoke all on function admin_records_private.require_admin(boolean)
    from public, anon, authenticated, service_role;
grant execute on function admin_records_private.require_admin(boolean)
    to mdlogger_admin_records_reader;

create function public.admin_records_check_access()
returns jsonb
language plpgsql stable security definer
set search_path = ''
as $$
begin
    perform admin_records_private.require_admin(false);
    return '{"allowed":true}'::jsonb;
end;
$$;

create function public.admin_list_duel_observations(
    filters jsonb,
    page_offset integer,
    page_size integer,
    newest_first boolean
)
returns jsonb
language plpgsql volatile security definer
set search_path = ''
-- PostgREST versions supporting function setting hoisting enforce this at the
-- request level. For other invocation paths, the date/candidate caps still apply.
set statement_timeout = '5s'
as $$
declare
    exact_keys constant text[] := array[
        'play_context_id', 'standing_kind', 'environment_version', 'my_deck',
        'opponent_deck', 'source_kind', 'result', 'turn_order', 'rank_tier'
    ];
    private_keys constant text[] := array[
        'play_context_id', 'environment_version', 'my_deck', 'opponent_deck', 'rank_tier'
    ];
    range_keys constant text[] := array['rank_level_min', 'rank_level_max', 'rating_min', 'rating_max'];
    candidate_limit constant integer := 20000;
    candidate_text_limit constant integer := 8 * 1024 * 1024;
    response_byte_limit constant integer := 2 * 1024 * 1024;
    top_groups constant integer := 25;
    actor uuid;
    audit_id uuid;
    normalized_filters jsonb;
    safe_filters jsonb;
    filter_key text;
    filter_value jsonb;
    filter_number numeric;
    filter_text text;
    date_from date;
    date_to date;
    local_dates text[];
    rank_min integer;
    rank_max integer;
    rating_min integer;
    rating_max integer;
    budget_error text;
    result_summary jsonb;
    result_rows jsonb;
    result_groups jsonb;
    result_has_more boolean;
    response jsonb;
begin
    actor := admin_records_private.require_admin(true);

    if page_offset is null or page_offset not between 0 and 10000
        or page_size is null or page_size not between 1 and 100
        or newest_first is null
    then
        raise exception using errcode = '22023', message = 'Invalid admin records page or sort';
    end if;

    if pg_catalog.jsonb_typeof(filters) is distinct from 'object'
        or pg_catalog.octet_length(filters::text) > 16384
        or pg_catalog.jsonb_typeof(filters -> 'start_date') is distinct from 'string'
        or pg_catalog.jsonb_typeof(filters -> 'end_date') is distinct from 'string'
        or (filters ->> 'start_date') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
        or (filters ->> 'end_date') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
    then
        raise exception using errcode = '22023', message = 'Invalid admin records filters or dates';
    end if;

    begin
        date_from := (filters ->> 'start_date')::date;
        date_to := (filters ->> 'end_date')::date;
    exception when invalid_datetime_format or datetime_field_overflow then
        raise exception using errcode = '22023', message = 'Invalid admin records dates';
    end;

    if date_to - date_from not between 0 and 91 then
        raise exception using errcode = '22023', message = 'Admin records dates must span 1 to 92 days';
    end if;

    normalized_filters := filters;
    safe_filters := '{}'::jsonb;
    for filter_key, filter_value in select key, value from pg_catalog.jsonb_each(filters)
    loop
        if filter_key in ('start_date', 'end_date') then
            null;
        elsif filter_key = any(exact_keys) then
            if pg_catalog.jsonb_typeof(filter_value) not in ('null', 'string') then
                raise exception using errcode = '22023', message = 'Invalid admin records exact filter';
            end if;
            filter_text := filters ->> filter_key;
            if pg_catalog.octet_length(filter_text) > 1024
                or (filter_key = 'standing_kind' and filter_text not in ('rank', 'rating', 'event_points'))
                or (filter_key = 'source_kind' and filter_text not in ('registered', 'guest', 'import'))
                or (filter_key = 'result' and filter_text not in ('win', 'lose'))
                or (filter_key = 'turn_order' and filter_text not in ('first', 'second'))
            then
                raise exception using errcode = '22023', message = 'Invalid admin records exact filter';
            end if;
            if filter_key = any(private_keys) and filter_text is not null then
                filter_value := '"exact"'::jsonb;
            end if;
        elsif filter_key = any(range_keys) then
            if pg_catalog.jsonb_typeof(filter_value) <> 'number' then
                raise exception using errcode = '22023', message = 'Admin records range bounds must be integers';
            end if;
            filter_number := (filters ->> filter_key)::numeric;
            if filter_number not between -2147483648 and 2147483647
                or filter_number <> pg_catalog.trunc(filter_number)
            then
                raise exception using errcode = '22023', message = 'Admin records range bounds must be integers';
            end if;
            filter_value := pg_catalog.to_jsonb(filter_number::integer);
            normalized_filters := pg_catalog.jsonb_set(normalized_filters, array[filter_key], filter_value);
        else
            raise exception using errcode = '22023', message = 'Unknown admin records filter';
        end if;
        safe_filters := safe_filters || pg_catalog.jsonb_build_object(filter_key, filter_value);
    end loop;

    rank_min := (normalized_filters ->> 'rank_level_min')::integer;
    rank_max := (normalized_filters ->> 'rank_level_max')::integer;
    rating_min := (normalized_filters ->> 'rating_min')::integer;
    rating_max := (normalized_filters ->> 'rating_max')::integer;
    if rank_min > rank_max or rating_min > rating_max then
        raise exception using errcode = '22023', message = 'Invalid admin records range order';
    end if;

    select pg_catalog.array_agg(pg_catalog.to_char((date_from + days.n)::timestamp, 'YYYY-MM-DD'))
    into local_dates
    from pg_catalog.generate_series(0, date_to - date_from) as days(n);

    -- Probe at most cap + 1 date candidates before optional filtering. The page,
    -- summary, and groups share one statement snapshot and never aggregate a sample.
    with candidates as materialized (
        select o.observation_id, o.contributor_key, o.played_at_local, o.timezone_offset_minutes,
            o.server_received_at, o.result, o.turn_order, o.my_deck, o.opp_deck, o.turns,
            o.end_reason, o.play_context_id, o.standing_kind, o.rank_tier_before,
            o.rank_tier_after, o.rank_division_before, o.rank_division_after, o.rating_before,
            o.rating_after, o.event_points_before, o.event_points_after, o.event_id,
            o.event_stage_id, o.environment_version_id, o.deck_catalog_version_id,
            o.client_version, o.payload_version, o.source_kind, o.withdrawn_at
        from analytics.duel_observations o
        where (pg_catalog.left(o.played_at_local, 10) collate pg_catalog."C") = any(local_dates)
        limit candidate_limit + 1
    ), budget as materialized (
        -- octet_length on text uses the stored length without expanding TOAST values.
        select case
            when count(*) > candidate_limit then 'Too many admin records candidates; narrow the date range'
            when sum(
                coalesce(pg_catalog.octet_length(c.my_deck), 0)::bigint
                + coalesce(pg_catalog.octet_length(c.opp_deck), 0)
                + coalesce(pg_catalog.octet_length(c.end_reason), 0)
                + coalesce(pg_catalog.octet_length(c.play_context_id), 0)
                + coalesce(pg_catalog.octet_length(c.rank_tier_before), 0)
                + coalesce(pg_catalog.octet_length(c.rank_tier_after), 0)
                + coalesce(pg_catalog.octet_length(c.event_id), 0)
                + coalesce(pg_catalog.octet_length(c.event_stage_id), 0)
                + coalesce(pg_catalog.octet_length(c.environment_version_id), 0)
                + coalesce(pg_catalog.octet_length(c.deck_catalog_version_id), 0)
                + coalesce(pg_catalog.octet_length(c.client_version), 0)
                + coalesce(pg_catalog.octet_length(c.contributor_key), 0)
            ) > candidate_text_limit then 'Admin records candidate text is too large; narrow the date range'
        end as error_message
        from candidates c
    ), matched as materialized (
        select c.* from candidates c
        where (select error_message from budget) is null
            and (not filters ? 'play_context_id' or c.play_context_id is not distinct from filters ->> 'play_context_id')
            and (not filters ? 'standing_kind' or c.standing_kind is not distinct from filters ->> 'standing_kind')
            and (not filters ? 'environment_version' or c.environment_version_id is not distinct from filters ->> 'environment_version')
            and (not filters ? 'my_deck' or c.my_deck is not distinct from filters ->> 'my_deck')
            and (not filters ? 'opponent_deck' or c.opp_deck is not distinct from filters ->> 'opponent_deck')
            and (not filters ? 'source_kind' or c.source_kind is not distinct from filters ->> 'source_kind')
            and (not filters ? 'result' or c.result is not distinct from filters ->> 'result')
            and (not filters ? 'turn_order' or c.turn_order is not distinct from filters ->> 'turn_order')
            and (not filters ? 'rank_tier' or c.rank_tier_before is not distinct from filters ->> 'rank_tier')
            and (rank_min is null or c.rank_division_before >= rank_min)
            and (rank_max is null or c.rank_division_before <= rank_max)
            and (rating_min is null or c.rating_before >= rating_min)
            and (rating_max is null or c.rating_before <= rating_max)
    ), active as materialized (
        select m.* from matched m where m.withdrawn_at is null
    ), per_contributor as (
        select grouping(a.my_deck, a.opp_deck, a.turn_order) as group_mask,
            a.my_deck, a.opp_deck, a.turn_order, a.contributor_key,
            count(*) as games,
            count(*) filter (where a.result = 'win') as wins,
            count(*) filter (where a.result = 'lose') as losses
        from active a
        group by grouping sets (
            (a.my_deck, a.contributor_key),
            (a.opp_deck, a.contributor_key),
            (a.my_deck, a.opp_deck, a.turn_order, a.contributor_key),
            (a.contributor_key)
        )
    ), group_totals as materialized (
        select p.group_mask, p.my_deck, p.opp_deck as opponent_deck, p.turn_order,
            sum(p.games)::bigint as games, sum(p.wins)::bigint as wins, sum(p.losses)::bigint as losses,
            count(p.contributor_key) as contributors,
            coalesce(max(p.games) filter (where p.contributor_key is not null), 0) as max_contributor_games
        from per_contributor p
        group by p.group_mask, p.my_deck, p.opp_deck, p.turn_order
    ), ranked_groups as (
        select g.*,
            row_number() over (partition by g.group_mask order by g.games desc,
                g.my_deck collate pg_catalog."C", g.opponent_deck collate pg_catalog."C",
                g.turn_order collate pg_catalog."C") as group_position
        from group_totals g where g.group_mask <> 7
    ), totals as (
        select count(*) as total,
            count(*) filter (where a.result = 'win') as wins,
            count(*) filter (where a.result = 'lose') as losses,
            count(*) filter (where a.result is null or a.result not in ('win', 'lose')) as unknown_results,
            count(*) filter (where a.turn_order = 'first') as first_games,
            count(*) filter (where a.turn_order = 'second') as second_games,
            count(*) filter (where a.turn_order is null) as missing_turn_order,
            count(*) filter (where a.my_deck is null) as missing_my_deck,
            count(*) filter (where a.opp_deck is null) as missing_opponent_deck,
            count(*) filter (where a.play_context_id is null) as missing_context,
            count(*) filter (where a.environment_version_id is null) as missing_environment,
            count(*) filter (where a.timezone_offset_minutes is null) as missing_timezone,
            (select count(*) from matched where withdrawn_at is not null) as withdrawn,
            coalesce((select contributors from group_totals where group_mask = 7), 0) as contributors,
            coalesce((select max_contributor_games from group_totals where group_mask = 7), 0) as max_contributor_games
        from active a
    ), page_window as materialized (
        select a.observation_id, a.played_at_local, a.timezone_offset_minutes,
            a.server_received_at, a.result, a.turn_order, a.my_deck, a.opp_deck as opponent_deck,
            a.turns, a.end_reason, a.play_context_id, a.standing_kind, a.rank_tier_before,
            a.rank_tier_after, a.rank_division_before, a.rank_division_after, a.rating_before,
            a.rating_after, a.event_points_before, a.event_points_after, a.event_id,
            a.event_stage_id, a.environment_version_id, a.deck_catalog_version_id,
            a.client_version, a.payload_version, a.source_kind
        from active a
        order by
            case when newest_first then a.played_at_local end collate pg_catalog."C" desc,
            case when newest_first then a.observation_id end desc,
            case when not newest_first then a.played_at_local end collate pg_catalog."C",
            case when not newest_first then a.observation_id end
        offset page_offset limit page_size + 1
    ), numbered_page as (
        select pg_catalog.to_jsonb(p) as row_data, row_number() over (order by
            case when newest_first then p.played_at_local end collate pg_catalog."C" desc,
            case when newest_first then p.observation_id end desc,
            case when not newest_first then p.played_at_local end collate pg_catalog."C",
            case when not newest_first then p.observation_id end
        ) as page_position
        from page_window p
    )
    select (select error_message from budget), pg_catalog.to_jsonb(totals),
        (select coalesce(pg_catalog.jsonb_agg(p.row_data order by p.page_position), '[]'::jsonb)
            from numbered_page p where p.page_position <= page_size),
        (select coalesce(pg_catalog.jsonb_agg(pg_catalog.jsonb_build_object(
                'grouping', case g.group_mask when 3 then 'my_deck' when 5 then 'opponent_deck' else 'matchup' end,
                'my_deck', g.my_deck, 'opponent_deck', g.opponent_deck, 'turn_order', g.turn_order,
                'games', g.games, 'wins', g.wins, 'losses', g.losses,
                'contributors', g.contributors, 'max_contributor_games', g.max_contributor_games
            ) order by case g.group_mask when 3 then 1 when 5 then 2 else 3 end, g.group_position), '[]'::jsonb)
            from ranked_groups g where g.group_position <= top_groups),
        (select count(*) > page_size from page_window)
    into budget_error, result_summary, result_rows, result_groups, result_has_more
    from totals;

    if budget_error is not null then
        raise exception using errcode = '54000', message = budget_error;
    end if;

    audit_id := pg_catalog.gen_random_uuid();
    response := pg_catalog.jsonb_build_object(
        'rows', result_rows, 'summary', result_summary, 'matchups', result_groups,
        'has_more', result_has_more, 'request_id', audit_id
    );
    if pg_catalog.octet_length(pg_catalog.convert_to(response::text, 'UTF8')) > response_byte_limit then
        raise exception using errcode = '54000', message = 'Admin records response too large; narrow the date range or page size';
    end if;

    -- Keep only a canonical SHA-256 and masked free-text filter values. Denials
    -- and failed/rolled-back statements are not successful query audit entries.
    begin
        insert into admin_records_private.query_audit (
            request_id, admin_user_id, filter_sha256, safe_filters,
            page_offset, page_size, newest_first, matched_count, returned_count
        ) values (
            audit_id, actor, pg_catalog.sha256(pg_catalog.convert_to(normalized_filters::text, 'UTF8')),
            safe_filters, page_offset, page_size, newest_first,
            (result_summary ->> 'total')::bigint, pg_catalog.jsonb_array_length(result_rows)
        );
        if not found then
            raise exception 'Admin records audit insert was skipped';
        end if;
    exception when others then
        raise exception using errcode = 'P0001', message = 'Admin records audit unavailable';
    end;

    return response;
end;
$$;

revoke all on function public.admin_records_check_access(),
    public.admin_list_duel_observations(jsonb, integer, integer, boolean)
    from public, anon, authenticated, service_role;
grant execute on function public.admin_records_check_access(),
    public.admin_list_duel_observations(jsonb, integer, integer, boolean) to authenticated;

-- Required only to hand off ownership. Runtime role has neither CREATE nor a login.
grant mdlogger_admin_records_reader to current_user with set true;
grant usage, create on schema public to mdlogger_admin_records_reader;
alter function public.admin_records_check_access() owner to mdlogger_admin_records_reader;
alter function public.admin_list_duel_observations(jsonb, integer, integer, boolean)
    owner to mdlogger_admin_records_reader;
revoke create on schema public from mdlogger_admin_records_reader;
revoke mdlogger_admin_records_reader from current_user;
