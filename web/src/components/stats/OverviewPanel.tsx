import { useMemo, useState } from "react";
import { rollingWins, streaks, summarize, windows, type Overview } from "../../games/analytics";
import { RANK_DIVISION_MAX, RANK_TIER_INDEX } from "../../games/rank";
import type { GameMode } from "../../games/types";
import { formatNumber, formatPlayedAt } from "../../i18n/format";
import { rankTierLabel } from "../../i18n/messages";
import { useI18n } from "../../i18n/useI18n";
import { CompareRow, Metrics, Rate } from "./Metrics";
import { SeriesChart } from "./SeriesChart";

function MovingRate({ outcomes, size }: { outcomes: string; size: number }) {
    const { t } = useI18n();
    const [selected, setSelected] = useState<number | null>(null);
    const points = useMemo(() => rollingWins(outcomes, size), [outcomes, size]);
    const path = useMemo(() => points.map((wins, index) =>
        (6 + index * 588 / Math.max(1, points.length - 1)).toFixed(2) + "," + (166 - 160 * wins / size)).join(" "), [points, size]);
    if (!points.length) return <p>{t("{n}판 더 필요합니다.", { n: size - outcomes.length })}</p>;
    const i = Math.min(selected ?? points.length - 1, points.length - 1);
    return <figure className="series-chart">
        <div className="moving-chart">
            <div><span>100%</span><span>50%</span><span>0%</span></div>
            <svg viewBox="0 0 600 172" aria-hidden="true">
                <path className="series-chart__axis" d="M6 6H594 M6 86H594 M6 166H594" />
                <polyline fill="none" className="series-chart__line" points={path} />
                <circle className="series-chart__dot" cx={6 + i * 588 / Math.max(1, points.length - 1)}
                    cy={166 - 160 * points[i] / size} r="5" />
            </svg>
        </div>
        <div className="series-chart__caption"><span>#{size}</span><span>#{outcomes.length}</span></div>
        {points.length > 1 && <input type="range" min={0} max={points.length - 1} value={i}
            aria-label={t("경기 순번")} aria-valuetext={"#" + (size + i)}
            onChange={event => setSelected(Number(event.target.value))} />}
        <figcaption aria-live="polite">#{size + i} · <Rate wins={points[i]} games={size} /></figcaption>
    </figure>;
}

export function OverviewPanel({ data, size, onSize, mode }: {
    data: Overview; size: number; onSize(n: number): void; mode: GameMode | undefined;
}) {
    const { t, language } = useI18n();
    const { summary, outcomes } = data;
    const recent = summarize(data.recent_rows.slice(-size));
    const streak = useMemo(() => streaks(outcomes), [outcomes]);
    const series = useMemo(() => {
        const points = data.series.filter(p => p.standing_kind === mode?.standing_kind);
        // Only the two endpoints are displayed or announced.
        function label(p: Overview["series"][number] | undefined) {
            if (!p) return "";
            return p.standing_kind === "rank"
                ? rankTierLabel(p.tier!, language) + " " + p.division
                : formatPlayedAt(p.played_at, language, "short") + " · " + formatNumber(p.value!, language);
        }
        return {
            values: points.map(p => p.standing_kind === "rank"
                ? (RANK_TIER_INDEX[p.tier!] ?? 0) * 5 + RANK_DIVISION_MAX - p.division!
                : p.value!),
            firstLabel: label(points[0]),
            lastLabel: label(points[points.length - 1]),
        };
    }, [data.series, mode?.standing_kind, language]);
    const current = !streak.length ? "—" : streak.length === 1
        ? t(streak.previous === "W" ? "직전 승" : "직전 패")
        : t(streak.previous === "W" ? "{n}연승" : "{n}연패", { n: streak.length });
    return <>
        <div className="stats-grid">
            {[[t("총 전적"), t("{total}판 {wins}승 {losses}패", { total: summary.games, wins: summary.wins, losses: summary.games - summary.wins })],
                [t("현재 연속 결과"), current], [t("최다 연승"), outcomes ? streak.longestWin : "—"],
                [t("최다 연패"), outcomes ? streak.longestLoss : "—"]].map(([label, value]) =>
                <div key={label} className="stat-card"><span className="stat-card__label">{label}</span>
                    <strong>{value}</strong></div>)}
        </div>
        {!outcomes && <p>{t("기록이 없습니다.")}</p>}
        <div className="outcomes">{t("최근 10판")}
            {[...outcomes.slice(-10)].map((result, index) => <span key={index} data-result={result}>
                {t(result === "W" ? "승" : "패")}</span>)} → {t("최신")}
        </div>
        <div className="segmented stats-filter" role="group" aria-label={t("최근 경기")}>
            {windows.map(n => <button type="button" key={n} aria-pressed={size === n} onClick={() => onSize(n)}
                className={"segmented__button" + (size === n ? " segmented__button--active" : "")}>{t("{n}판", { n })}</button>)}
        </div>
        <p>{t("최근 {n}판 / 선택 {size}판", { n: recent.games, size })}</p>
        <div role="table" aria-label={t("종합 분석")} className="comparison">
            <CompareRow label={t("지표")} left={t("최근")} right={t("전체")} delta={t("차이")} />
            <Metrics a={summary} b={recent} recent />
        </div>
        <section className="section-surface">
            <h2 className="section-surface__title">{t("이동 승률")} · {t("{n}판", { n: size })}</h2>
            <MovingRate key={size} outcomes={outcomes} size={size} />
        </section>
        {mode && <section className="section-surface">
            <h2 className="section-surface__title">{t("시계열")}</h2>
            <SeriesChart {...series} step={mode.standing_kind === "rank"} />
        </section>}
    </>;
}
