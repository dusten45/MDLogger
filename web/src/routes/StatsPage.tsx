import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { useAuth } from "../auth/useAuth";
import { DeckAnalysis, type Filters } from "../components/stats/DeckAnalysis";
import { ConfidenceHelp } from "../components/stats/Metrics";
import { OverviewPanel } from "../components/stats/OverviewPanel";
import { SeasonComparison } from "../components/stats/SeasonComparison";
import { defaultWindow, seasonOptions, unrestricted, type Analysis, type Available } from "../games/analytics";
import { useSessionQueries } from "../games/recordContext";
import { useNetworkStatus } from "../lib/useNetworkStatus";
import type { GameMode, StandingKind } from "../games/types";
import { formatModeName } from "../i18n/modeNames";
import { useI18n } from "../i18n/useI18n";
import "./stats.css";

const views = { overview: "종합 분석", decks: "덱 분석", seasons: "시즌 비교" } as const;

export function StatsPage() {
    const { isSessionCurrent } = useAuth();
    const queries = useSessionQueries();
    const revision = useSyncExternalStore(queries.subscribe, queries.getRevision);
    const online = useNetworkStatus();
    const { language, t } = useI18n();
    const [view, setView] = useState<Analysis["view"]>("overview");
    const [modes, setModes] = useState<GameMode[] | undefined>(() => queries.cachedModes(true));
    const [checkingModes, setCheckingModes] = useState(false);
    const [decks, setDecks] = useState(() => queries.cachedDecks());
    const [modesFailed, setModesFailed] = useState(false);
    const [mode, setMode] = useState("");
    const [size, setSize] = useState<number>(defaultWindow);
    const [filters, setFilters] = useState<Filters>({ mine: unrestricted, opponent: unrestricted, order: "" });
    const [available, setAvailable] = useState<Available[]>(() => {
        const cached = queries.cachedAnalysis("seasons", null, null);
        return cached?.view === "seasons" ? cached.available : [];
    });
    const [kind, setKind] = useState<StandingKind>("rank");
    const [selected, setSelected] = useState<[string, string]>();
    const [reload, setReload] = useState(0);
    const refreshRequested = useRef(false);
    const seasons = seasonOptions(available, kind);
    const latest = seasons[0];
    const previous = seasons.find(row => row.play_context_id !== latest?.play_context_id);
    const [a, b] = selected ?? [previous?.id, latest?.id];
    const comparing = view === "seasons";
    const first = comparing ? (a && b ? a : null) : mode || null;
    const second = comparing && a && b ? b : null;
    // A quick return to the same filter or coming back online starts a new
    // check even when its cache key is identical to the last successful one.
    const request = useMemo(() => ({ view, first, second, revision, reload, online }),
        [view, first, second, revision, reload, online]);
    const [reply, setReply] = useState<{ request: typeof request; data?: Analysis }>();
    const completed = reply?.request === request ? reply : undefined;
    const failed = completed && !completed.data;
    const current = modes?.find(row => row.id === mode);
    const needsMode = !comparing && !!first;
    const waitingForMode = needsMode && (!modes || checkingModes || modesFailed);
    const invalidMode = needsMode && !!modes && !current?.play_context_id;
    const data = online && (!needsMode || current?.play_context_id)
        ? completed?.data ?? queries.cachedAnalysis(view, first, second)
        : undefined;

    useEffect(() => {
        if (!online) return;
        let cancelled = false;
        queries.modes(true, reload > 0).then(rows => {
            if (!cancelled && isSessionCurrent()) {
                setModes(rows);
                setCheckingModes(false);
                setModesFailed(false);
            }
        }).catch(() => { if (!cancelled && isSessionCurrent()) setModesFailed(true); });
        queries.decks.read(reload > 0).then(rows => {
            if (!cancelled && isSessionCurrent()) setDecks(rows);
        });
        return () => { cancelled = true; };
    }, [queries, reload, isSessionCurrent, online]);

    useEffect(() => {
        // The all-modes overview has no dependency on either catalog.
        if (!request.online || waitingForMode || invalidMode) return;
        let cancelled = false;
        const freshness = refreshRequested.current ? "fresh" : "shared";
        refreshRequested.current = false;
        queries.analysis(request.view, request.first, request.second, freshness).then(next => {
            if (cancelled || !isSessionCurrent()) return;
            if (next.view === "seasons") setAvailable(next.available);
            setReply({ request, data: next });
        }).catch(() => { if (!cancelled && isSessionCurrent()) setReply({ request }); });
        return () => { cancelled = true; };
    }, [queries, request, waitingForMode, invalidMode, isSessionCurrent]);

    function refresh() {
        refreshRequested.current = true;
        setModesFailed(false);
        setCheckingModes(true);
        setReload(n => n + 1);
    }
    function seasonPicker(label: "A" | "B", value: string, other: string) {
        const otherContext = seasons.find(item => item.id === other)?.play_context_id;
        return <label>{label}
            <select value={value} onChange={e => setSelected(label === "A" ? [e.target.value, other] : [other, e.target.value])}>
                {seasons.map(item => <option key={item.id} value={item.id}
                    disabled={item.play_context_id === otherContext}>
                    {formatModeName(item.display_name, language)} · {t("{n}판", { n: item.games })}
                </option>)}
            </select>
        </label>;
    }
    return <section className="stats-page" aria-labelledby="stats-title">
        <div className="stats-actions">
            <h1 id="stats-title" className="page-title">{t("통계")}</h1>
            <button type="button" onClick={refresh}>{t("새로고침")}</button>
        </div>
        <div className="segmented stats-filter" role="group" aria-label={t("통계")}>
            {(Object.keys(views) as Analysis["view"][]).map(id => <button key={id} type="button"
                className={"segmented__button" + (view === id ? " segmented__button--active" : "")}
                aria-pressed={view === id} onClick={() => setView(id)}>{t(views[id])}</button>)}
        </div>
        {comparing ? <>
            <select aria-label={t("모드")} value={kind} onChange={e => {
                setKind(e.target.value as StandingKind);
                setSelected(undefined);
            }}>
                <option value="rank">{t("랭크전")}</option>
                <option value="rating">{t("레이팅전")}</option>
                <option value="event_points">{t("이벤트")}</option>
            </select>
            {a && b && <div className="stats-actions">
                {seasonPicker("A", a, b)}
                <button type="button" aria-label={t("비교 순서 바꾸기")} onClick={() => setSelected([b, a])}>⇄</button>
                {seasonPicker("B", b, a)}
            </div>}
        </> : <label>{t("모드 필터")}
            <select value={mode} onChange={e => setMode(e.target.value)}>
                <option value="">{t("전체")}</option>
                {modes?.map(m => <option key={m.id} value={m.id} disabled={!m.play_context_id}>
                    {formatModeName(m.display_name, language)}
                </option>)}
            </select>
        </label>}
        {(failed || modesFailed || invalidMode) && <div role="alert">
            <p>{modesFailed ? t("모드 목록을 불러오지 못했습니다.")
                : data ? t("최신 통계를 불러오지 못해 이전 결과를 표시합니다.") : t("통계를 불러오지 못했습니다.")}</p>
            <button type="button" onClick={refresh}>{t("다시 시도")}</button>
        </div>}
        {data && !completed && !(waitingForMode && modesFailed)
            && <p role="status">{t("통계를 갱신하고 있습니다…")}</p>}
        {!data
            ? online && !failed && !invalidMode && !(waitingForMode && modesFailed)
                && <p role="status">{t("통계를 불러오는 중...")}</p>
            : data.view === "overview" ? <OverviewPanel data={data} size={size} onSize={setSize} mode={current} />
            : data.view === "decks" ? <DeckAnalysis pairs={data.pairs} decks={decks} filters={filters} update={setFilters} />
            : data.a && data.b ? <SeasonComparison decks={decks} a={data.a} b={data.b} />
            : <p>{t("비교할 다른 회차가 필요합니다.")}</p>}
        <ConfidenceHelp />
    </section>;
}
