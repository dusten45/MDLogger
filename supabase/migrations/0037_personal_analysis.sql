-- Personal analysis reads a single statement snapshot under the caller's RLS.
create function public.get_personal_analysis(
    p_view text, p_mode_id text default null, p_compare_mode_id text default null
) returns jsonb
language plpgsql stable security invoker set search_path = ''
as $$
declare
    owner_id uuid := auth.uid();
    mode_a public.game_modes%rowtype;
    mode_b public.game_modes%rowtype;
    response jsonb;
    data jsonb;
    selected_context text;
    monthly constant text := '^(rank|rating)-[0-9]{4}-(0[1-9]|1[0-2])$';
begin
    if owner_id is null then
        raise exception 'authentication required' using errcode = '28000';
    end if;
    if public.get_game_epoch() is distinct from 'themes-1' then
        raise exception 'game epoch mismatch' using errcode = '22023';
    end if;
    if p_view is null or p_view not in ('overview','decks','seasons')
        or (p_view <> 'seasons' and p_compare_mode_id is not null)
        or (p_view = 'seasons' and (p_mode_id is null) <> (p_compare_mode_id is null)) then
        raise exception 'invalid analysis selection' using errcode = '22023';
    end if;
    if p_mode_id is not null then
        select * into mode_a from public.game_modes where id = p_mode_id;
        if nullif(mode_a.play_context_id, '') is null then
            raise exception 'invalid mode' using errcode = '22023';
        end if;
    end if;
    if p_compare_mode_id is not null then
        select * into mode_b from public.game_modes where id = p_compare_mode_id;
        if nullif(mode_b.play_context_id, '') is null
            or mode_a.play_context_id = mode_b.play_context_id
            or mode_a.standing_kind <> mode_b.standing_kind
            or (mode_a.standing_kind <> 'event_points' and
                (mode_a.id !~ monthly or mode_b.id !~ monthly
                 or split_part(mode_a.id, '-', 1) <> mode_a.standing_kind
                 or split_part(mode_b.id, '-', 1) <> mode_b.standing_kind)) then
            raise exception 'incompatible seasons' using errcode = '22023';
        end if;
    end if;

    select jsonb_build_object('view', p_view, 'mode_id', p_mode_id,
        'snapshot_version', coalesce(max(change_version), 0))
    into response from public.games where user_id = owner_id;

    if p_view = 'decks' then
        select coalesce(jsonb_agg(to_jsonb(p)), '[]'::jsonb) into data from (
            select my_deck, opp_deck, turn_order, count(*) as games,
                count(*) filter (where result = 'win') as wins
            from public.games where user_id = owner_id and deleted_at is null
                and result in ('win','lose')
                and (p_mode_id is null or play_context_id = mode_a.play_context_id)
            group by my_deck, opp_deck, turn_order
        ) p;
        return response || jsonb_build_object('pairs', data);
    end if;

    if p_view = 'seasons' then
        select coalesce(jsonb_agg(to_jsonb(s) order by s.id desc), '[]'::jsonb) into data from (
            select m.id, m.standing_kind, m.display_name, m.play_context_id, m.season_label,
                m.is_active, m.sort_order, count(g.id) as games, max(g.played_at) as last_played_at
            from public.game_modes m left join public.games g
                on g.user_id = owner_id and g.play_context_id = m.play_context_id
                and g.deleted_at is null and g.result in ('win','lose')
            where nullif(m.play_context_id,'') is not null
                and (m.standing_kind = 'event_points'
                    or (m.id ~ monthly and split_part(m.id,'-',1) = m.standing_kind))
            group by m.id
        ) s;
        response := response || jsonb_build_object('available', data);
        if p_mode_id is null then return response; end if;
    end if;

    for i in 1..(case when p_view = 'seasons' then 2 else 1 end) loop
        selected_context := case when i = 1 then mode_a.play_context_id else mode_b.play_context_id end;
        with live as materialized (
            select id, played_at, result, turn_order, turns, standing_kind, event_points_after, rating_after,
                rank_tier_after, rank_division_after, my_deck, opp_deck
            from public.games where user_id = owner_id and deleted_at is null
                and result in ('win','lose')
                and (selected_context is null or play_context_id = selected_context)
        ), summary as (
            select count(*) as games, count(*) filter (where result = 'win') as wins,
                count(*) filter (where turn_order = 'first') as first_games,
                count(*) filter (where turn_order = 'first' and result = 'win') as first_wins,
                count(*) filter (where turn_order = 'second') as second_games,
                count(*) filter (where turn_order = 'second' and result = 'win') as second_wins,
                coalesce(sum(turns) filter (where turns >= 0), 0) as turns_sum,
                count(*) filter (where turns >= 0) as turns_count
            from live
        ), recent as (
            select id, played_at, result, turn_order, turns from live order by played_at desc, id desc limit 100
        ), mine as (
            select my_deck as deck, count(*) as games from live group by my_deck
        ), opponents as (
            select opp_deck as deck, count(*) as games from live group by opp_deck
        )
        select jsonb_build_object('summary', (select to_jsonb(s) from summary s),
            'outcomes', (select coalesce(string_agg(case result when 'win' then 'W' else 'L' end,
                '' order by played_at, id), '') from live))
        || case when p_view = 'overview' then jsonb_build_object(
            'recent_rows', (select coalesce(jsonb_agg(jsonb_build_object(
                'result', result, 'turn_order', turn_order, 'turns', turns)
                order by played_at, id), '[]'::jsonb) from recent),
            'series', (select coalesce(jsonb_agg(jsonb_build_object(
                'played_at', played_at, 'standing_kind', standing_kind,
                'value', case when standing_kind = 'event_points' then event_points_after else rating_after end,
                'tier', rank_tier_after, 'division', rank_division_after
            ) order by played_at, id), '[]'::jsonb) from live where selected_context is not null and
                ((standing_kind = 'event_points' and event_points_after is not null)
                 or (standing_kind = 'rating' and rating_after is not null)
                 or (standing_kind = 'rank' and rank_tier_after is not null and rank_division_after is not null))))
        else jsonb_build_object(
            'mode_id', case when i = 1 then mode_a.id else mode_b.id end,
            'top_my', (select coalesce(jsonb_agg(to_jsonb(m) order by deck collate "C"), '[]'::jsonb)
                from mine m where games = (select max(games) from mine)),
            'top_opp', (select coalesce(jsonb_agg(to_jsonb(o) order by deck collate "C"), '[]'::jsonb)
                from opponents o where games = (select max(games) from opponents)))
        end into data;
        if p_view = 'overview' then return response || data; end if;
        response := response || jsonb_build_object(case when i = 1 then 'a' else 'b' end, data);
    end loop;
    return response;
end
$$;
revoke all on function public.get_personal_analysis(text,text,text) from public, anon;
grant execute on function public.get_personal_analysis(text,text,text) to authenticated;
notify pgrst, 'reload schema';
