// 통계 화면: 서버의 동일 snapshot에서 전체 집계와 모드별 차트 값을 읽는다.

import { useEffect, useMemo, useState } from "react";
import { SeriesChart, type SeriesPoint } from "../components/stats/SeriesChart";
import { getGameStatistics, type GameStatistics } from "../games/gameApi";
import { listGameModes } from "../games/modes";
import { RANK_DIVISION_MAX, RANK_TIER_INDEX } from "../games/rank";
import type { GameMode } from "../games/types";
import { formatNumber, formatPlayedAt } from "../i18n/format";
import { rankTierLabel } from "../i18n/messages";
import { formatModeName } from "../i18n/modeNames";
import { useI18n } from "../i18n/useI18n";
import type { UiLanguage } from "../settings/webSettings";
import "./stats.css";

interface Message {
    kind: "error";
    text: string;
}

const ONE_DECIMAL = { minimumFractionDigits: 1, maximumFractionDigits: 1 } as const;
const PERCENT = { style: "percent", ...ONE_DECIMAL } as const;

export function StatsPage() {
    const { formatDeck, language, t } = useI18n();
    const [modes, setModes] = useState<GameMode[]>([]);
    const [stats, setStats] = useState<{ context: string | null; data: GameStatistics } | null>(null);
    const [filter, setFilter] = useState<string>("all");
    const [message, setMessage] = useState<Message | null>(null);
    const [loading, setLoading] = useState(true);
    const [reload, setReload] = useState(0);
    const selectedMode = modes.find((mode) => mode.id === filter) ?? null;
    const contextId = selectedMode?.play_context_id ?? null;

    useEffect(() => {
        let cancelled = false;
        Promise.all([listGameModes({ includeInactive: true }), getGameStatistics(contextId)])
            .then(([modeRows, data]) => {
                if (cancelled) {
                    return;
                }
                setModes(modeRows);
                setStats({ context: contextId, data });
                setMessage(null);
            })
            .catch(() => {
                if (!cancelled) {
                    setMessage({
                        kind: "error",
                        text: "통계를 불러오지 못했습니다.",
                    });
                }
            })
            .finally(() => {
                if (!cancelled) {
                    setLoading(false);
                }
            });
        return () => {
            cancelled = true;
        };
    }, [contextId, reload]);

    const data = stats?.context === contextId ? stats.data : null;
    const summary = data?.summary;
    const matchups = data?.matchups ?? [];

    const series = useMemo(() => {
        if (selectedMode === null || !data) {
            return null;
        }
        if (selectedMode.standing_kind !== "rank") {
            return data.series.filter((point) => point.standing_kind === selectedMode.standing_kind).map((point): SeriesPoint => ({
                label: `${formatPlayedAt(point.played_at, language, "short")} · ${formatNumber(point.value!, language)}`,
                value: point.value!,
            }));
        }
        return data.series.filter((point) => point.standing_kind === "rank").map((point): SeriesPoint => ({
            label: rankLabel(point.tier!, point.division!, language),
            value: rankValue(point.tier!, point.division!),
        }));
    }, [selectedMode, data, language]);

    if (loading && modes.length === 0) {
        return <p className="auth-loading">{t("통계를 불러오는 중...")}</p>;
    }

    return (
        <section aria-labelledby="stats-title" className="stats-page">
            <h1 id="stats-title" className="page-title">
                {t("통계")}
            </h1>

            <div
                className="segmented stats-filter"
                role="group"
                aria-label={t("모드 필터")}
            >
                <button
                    type="button"
                    className={
                        filter === "all"
                            ? "segmented__button segmented__button--active"
                            : "segmented__button"
                    }
                    aria-pressed={filter === "all"}
                    onClick={() => { setFilter("all"); setLoading(true); setReload((n) => n + 1); }}
                >
                    {t("전체")}
                </button>
                {modes.map((mode) => (
                    <button
                        key={mode.id}
                        type="button"
                        className={
                            filter === mode.id
                                ? "segmented__button segmented__button--active"
                                : "segmented__button"
                        }
                        aria-pressed={filter === mode.id}
                        onClick={() => { setFilter(mode.id); setLoading(true); setReload((n) => n + 1); }}
                    >
                        {formatModeName(mode.display_name, language)}
                    </button>
                ))}
            </div>

            {message ? (
                <p className="form-message form-message--error" role="status">
                    {t(message.text)}
                </p>
            ) : null}

            <button type="button" onClick={() => { setLoading(true); setReload((n) => n + 1); }} disabled={loading}>
                {t("새로고침")}
            </button>
            {loading ? <p role="status">{t("통계를 불러오는 중...")}</p> : null}

            {summary ? <>
                <div className="stats-grid">
                    <StatCard label={t("전체")} value={formatNumber(summary.total, language)} />
                    <StatCard label={t("승")} value={formatNumber(summary.wins, language)} />
                    <StatCard label={t("패")} value={formatNumber(summary.losses, language)} />
                    <StatCard
                        label={t("승률")}
                        value={formatNumber(summary.winrate / 100, language, PERCENT)}
                    />
                    <StatCard
                        label={t("선공 승률")}
                        value={formatNumber(summary.first_winrate / 100, language, PERCENT)}
                    />
                    <StatCard
                        label={t("후공 승률")}
                        value={formatNumber(summary.second_winrate / 100, language, PERCENT)}
                    />
                    <StatCard
                        label={t("평균 턴")}
                        value={formatNumber(summary.avg_turns, language, ONE_DECIMAL)}
                    />
                </div>

                {series !== null ? (
                    <section
                        className="section-surface"
                        aria-labelledby="series-title"
                    >
                        <h2 id="series-title" className="section-surface__title">
                            {t("시계열")}
                        </h2>
                        <SeriesChart
                            points={series}
                            step={selectedMode?.standing_kind === "rank"}
                        />
                    </section>
                ) : null}

                <section
                    className="section-surface"
                    aria-labelledby="matchups-title"
                >
                    <h2 id="matchups-title" className="section-surface__title">
                        {t("덱 매치업")}
                    </h2>
                    {matchups.length === 0 ? (
                        <p className="page-description">{t("기록이 없습니다.")}</p>
                    ) : (
                        <table className="matchup-table">
                            <thead>
                                <tr>
                                    <th scope="col">{t("상대 덱")}</th>
                                    <th scope="col">{t("경기")}</th>
                                    <th scope="col">{t("승")}</th>
                                    <th scope="col">{t("패")}</th>
                                    <th scope="col">{t("승률")}</th>
                                </tr>
                            </thead>
                            <tbody>
                                {matchups.map((row) => (
                                    <tr key={row.deck}>
                                        <th scope="row">{formatDeck(row.deck)}</th>
                                        <td>{formatNumber(row.games, language)}</td>
                                        <td>{formatNumber(row.wins, language)}</td>
                                        <td>{formatNumber(row.losses, language)}</td>
                                        <td>{formatNumber(row.winrate / 100, language, PERCENT)}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    )}
                </section>
            </> : null}
        </section>
    );
}

function StatCard({
    label: cardLabel,
    value,
}: {
    label: string;
    value: string;
}) {
    return (
        <div className="stat-card">
            <span className="stat-card__label">{cardLabel}</span>
            <span className="stat-card__value">{value}</span>
        </div>
    );
}

function rankValue(tier: string, division: number): number {
    const tierIndex = RANK_TIER_INDEX[tier] ?? 0;
    return tierIndex * 5 + (RANK_DIVISION_MAX - division);
}

function rankLabel(
    tier: string,
    division: number,
    language: UiLanguage = "ko",
): string {
    return `${rankTierLabel(tier, language)} ${division}`;
}
