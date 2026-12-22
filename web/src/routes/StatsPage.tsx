import { useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { DeckAnalysis, type Filters } from "../components/stats/DeckAnalysis";
import { ConfidenceHelp } from "../components/stats/Metrics";
import { OverviewPanel } from "../components/stats/OverviewPanel";
import { SeasonComparison } from "../components/stats/SeasonComparison";
import { fetchDecks } from "../decks/deckCatalog";
import { seasonOptions, unrestricted, type Analysis, type Available } from "../games/analytics";
import { getPersonalAnalysis } from "../games/gameApi";
import { listGameModes } from "../games/modes";
import type { GameMode, StandingKind } from "../games/types";
import { formatModeName } from "../i18n/modeNames";
import { useI18n } from "../i18n/useI18n";
import "./stats.css";

const views = { overview: "종합 분석", decks: "덱 분석", seasons: "시즌 비교" } as const;

export function StatsPage() {
    const { isSessionCurrent } = useAuth();
    const { language, t } = useI18n();
    const [view, setView] = useState<Analysis["view"]>("overview");
    const [info, setInfo] = useState<{ modes: GameMode[]; decks: string[] }>();
    const [mode, setMode] = useState("");
    const [size, setSize] = useState(20);
    const [filters, setFilters] = useState<Filters>({ mine: unrestricted, opponent: unrestricted, order: "" });
    const [available, setAvailable] = useState<Available[]>([]);
    const [kind, setKind] = useState<StandingKind>("rank");
    const [selected, setSelected] = useState<[string, string]>();
    const [reply, setReply] = useState<{ key: string; data: Analysis }>();
    const [error, setError] = useState("");
    const [reload, setReload] = useState(0);
    const version = useRef(0);
    const seasons = seasonOptions(available, kind);
    const latest = seasons[0];
    const previous = seasons.find(row => row.play_context_id !== latest?.play_context_id);
    const [a, b] = selected ?? [previous?.id, latest?.id];
    const comparing = view === "seasons";
    const first = comparing ? (a && b ? a : null) : mode || null;
    const second = comparing && a && b ? b : null;
    const key = JSON.stringify([view, first, second, reload]);
    const data = reply?.key === key ? reply.data : null;
    const current = info?.modes.find(row => row.id === mode);

    useEffect(() => {
        if (info) return;
        let cancelled = false;
        Promise.all([listGameModes({ includeInactive: true }), fetchDecks()])
            .then(([modes, decks]) => {
                if (!cancelled && isSessionCurrent()) setInfo({ modes, decks });
            }).catch(() => { if (!cancelled) setError("modes"); });
        return () => { cancelled = true; };
    }, [info, reload, isSessionCurrent]);

    useEffect(() => {
        if (!info) return;
        if (!comparing && first && !info.modes.some(m => m.id === first && m.play_context_id)) {
            setError(key);
            return;
        }
        let cancelled = false;
        getPersonalAnalysis(view, first, second).then(next => {
            if (cancelled || !isSessionCurrent()) return;
            if (next.snapshot_version < version.current) throw new Error("Stale snapshot");
            version.current = next.snapshot_version;
            if (next.view === "seasons") setAvailable(next.available);
            setReply({ key, data: next });
            setError("");
        }).catch(() => { if (!cancelled && isSessionCurrent()) setError(key); });
        return () => { cancelled = true; };
    }, [info, comparing, view, first, second, key, isSessionCurrent]);

    function refresh() {
        setError("");
        setReply(undefined);
        setInfo(undefined);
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
                {info?.modes.map(m => <option key={m.id} value={m.id} disabled={!m.play_context_id}>
                    {formatModeName(m.display_name, language)}
                </option>)}
            </select>
        </label>}
        {error === key || error === "modes" ? <div role="alert">
            <p>{t("통계를 불러오지 못했습니다.")}</p>
            <button type="button" onClick={refresh}>{t("다시 시도")}</button>
        </div> : !data || !info ? <p role="status">{t("통계를 불러오는 중...")}</p>
            : data.view === "overview" ? <OverviewPanel data={data} size={size} onSize={setSize} mode={current} />
            : data.view === "decks" ? <DeckAnalysis pairs={data.pairs} decks={info.decks} filters={filters} update={setFilters} />
            : data.a && data.b ? <SeasonComparison a={data.a} b={data.b} />
            : <p>{t("비교할 다른 회차가 필요합니다.")}</p>}
        <ConfidenceHelp />
    </section>;
}
