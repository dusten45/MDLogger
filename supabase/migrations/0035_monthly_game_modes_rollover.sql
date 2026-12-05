create table public.game_mode_monthly_rollovers (
    season_month date primary key check (season_month = date_trunc('month', season_month)::date),
    activated_at timestamptz,
    previous_deactivated_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
alter table public.game_mode_monthly_rollovers enable row level security;
revoke all on table public.game_mode_monthly_rollovers from public, anon, authenticated;
revoke all on table public.game_mode_monthly_rollovers from service_role;
grant select on table public.game_mode_monthly_rollovers to service_role;

create function public.rollover_monthly_game_modes(
    p_reference_date date default null,
    p_force boolean default false,
    p_deactivate_previous boolean default null
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
    v_ref_date date := coalesce(p_reference_date, (now() at time zone 'utc')::date);
    v_target_month date := date_trunc('month', v_ref_date)::date;
    v_should_deactivate_prev boolean := coalesce(p_deactivate_previous, extract(day from v_ref_date)::int >= 2);
    v_month_id text := to_char(v_target_month, 'YYYY-MM');
    v_label text := to_char(v_target_month, 'YY.MM');
    v_ledger public.game_mode_monthly_rollovers%rowtype;
    v_mode record;
    v_activated text[] := '{}';
    v_deactivated text[] := '{}';
    v_skipped_activation boolean := false;
    v_skipped_deactivation boolean := false;
begin
    if auth.role() is distinct from 'service_role' and not (
        coalesce(auth.role(), '') = ''
        and session_user in ('postgres', 'supabase_admin')
        and coalesce(current_setting('role', true), 'none') in ('none', '', 'postgres', 'supabase_admin')
    ) then
        raise exception 'admin role required' using errcode = '42501';
    end if;

    perform pg_advisory_xact_lock(hashtextextended('game_mode_monthly_rollover', 0));
    insert into public.game_mode_monthly_rollovers (season_month) values (v_target_month)
    on conflict (season_month) do nothing;
    select * into strict v_ledger from public.game_mode_monthly_rollovers
    where season_month = v_target_month for update;

    if v_ledger.activated_at is null or p_force then
        for v_mode in
            select kind || '-' || v_month_id as id, kind, v_label || ' ' || name as display_name,
                kind || '_' || to_char(v_target_month, 'YYYY_MM') as context_id, sort_order
            from (values ('rank', '랭크', 0), ('rating', '레이팅', 1)) as modes(kind, name, sort_order)
            order by sort_order
        loop
            if p_force then
                insert into public.game_modes as gm
                    (id, standing_kind, display_name, play_context_id, sort_order, is_active, season_label)
                values (v_mode.id, v_mode.kind, v_mode.display_name, v_mode.context_id, v_mode.sort_order, true, v_label)
                on conflict (id) do update set
                    standing_kind = excluded.standing_kind, display_name = excluded.display_name,
                    play_context_id = excluded.play_context_id, sort_order = excluded.sort_order,
                    is_active = true, season_label = excluded.season_label, updated_at = now()
                where gm.standing_kind <> 'event_points';
            else
                insert into public.game_modes as gm
                    (id, standing_kind, display_name, play_context_id, sort_order, is_active, season_label)
                values (v_mode.id, v_mode.kind, v_mode.display_name, v_mode.context_id, v_mode.sort_order, true, v_label)
                on conflict (id) do update set is_active = true, updated_at = now()
                where gm.is_active is distinct from true and gm.standing_kind <> 'event_points';
            end if;
            if found then
                v_activated := array_append(v_activated, v_mode.id);
            end if;
        end loop;
        update public.game_mode_monthly_rollovers
        set activated_at = coalesce(activated_at, now()), updated_at = now()
        where season_month = v_target_month;
    else
        v_skipped_activation := true;
    end if;

    if v_should_deactivate_prev and (v_ledger.previous_deactivated_at is null or p_force) then
        with deactivated as (
            update public.game_modes
            set is_active = false, updated_at = now()
            where standing_kind in ('rank', 'rating') and is_active
                and id ~ ('^' || standing_kind || '-[0-9]{4}-(0[1-9]|1[0-2])$')
                and id < (standing_kind || '-' || v_month_id)
            returning id
        )
        select coalesce(array_agg(id order by id), '{}'::text[]) into v_deactivated from deactivated;
        update public.game_mode_monthly_rollovers
        set previous_deactivated_at = coalesce(previous_deactivated_at, now()), updated_at = now()
        where season_month = v_target_month;
    else
        v_skipped_deactivation := true;
    end if;

    return jsonb_build_object(
        'reference_date', to_char(v_ref_date, 'YYYY-MM-DD'), 'season_month', to_char(v_target_month, 'YYYY-MM-DD'),
        'season_label', v_label, 'activated', v_activated, 'deactivated', v_deactivated,
        'skipped_activation', v_skipped_activation, 'skipped_deactivation', v_skipped_deactivation
    );
end;
$$;
revoke all on function public.rollover_monthly_game_modes(date, boolean, boolean) from public, anon, authenticated;
grant execute on function public.rollover_monthly_game_modes(date, boolean, boolean) to service_role;

create extension if not exists pg_cron with schema pg_catalog;
select cron.unschedule(jobid) from cron.job where jobname = 'mdlogger-monthly-game-modes-rollover';
select cron.schedule('mdlogger-monthly-game-modes-rollover', '0 0 * * *', 'select public.rollover_monthly_game_modes();');
