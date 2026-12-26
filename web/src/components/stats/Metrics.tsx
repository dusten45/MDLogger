import type { ReactNode } from "react";
import { decimal, difference, fields, interval, sample, type Field, type Summary } from "../../games/analytics";
import { useI18n } from "../../i18n/useI18n";

export function Rate({ wins, games }: { wins: number; games: number }) {
    const { t } = useI18n();
    if (!games) return <>—</>;
    return <span className="stat-rate">
        <strong>{decimal(wins * 100, games)}%</strong>{" · "}{t("{wins}승/{games}판", { wins, games })}
        <small>{t("90% 신뢰 구간")} {interval(wins, games)}</small>
    </span>;
}

export function Measure({ summary, field }: { summary: Summary; field: Field }) {
    const { t } = useI18n();
    const [value, n] = sample(summary, field);
    if (field === "turns") return <>{decimal(value, n)} · {t("{n}판", { n })}</>;
    return <Rate wins={value} games={n} />;
}

export function CompareRow({ label, left, right, delta }: {
    label: string; left: ReactNode; right: ReactNode; delta?: ReactNode;
}) {
    return <div className="compare-row" role="row">
        <strong role="rowheader">{label}</strong>
        <div role="cell">{left}</div>
        <div role="cell">{right}</div>
        <div role="cell" className="compare-change">{delta}</div>
    </div>;
}

export function Metrics({ a, b, recent = false }: { a: Summary; b: Summary; recent?: boolean }) {
    const { t } = useI18n();
    const labels: Record<Field, string> = {
        overall: t("전체 승률"), first: t("선공 승률"), second: t("후공 승률"), turns: t("평균 턴"),
    };
    return <>{fields.map(field => {
        const diff = recent && a.games === b.games ? "—" : difference(a, b, field);
        return <CompareRow key={field} label={labels[field]}
            left={<Measure summary={recent ? b : a} field={field} />}
            right={<Measure summary={recent ? a : b} field={field} />}
            delta={diff === "—" ? diff : diff + (field === "turns" ? " " + t("턴") : "%p")} />;
    })}</>;
}

export function ConfidenceHelp() {
    const { t } = useI18n();
    return <details className="stats-help"><summary>{t("90% 신뢰 구간")}</summary>
        <p>{t("조건이 비슷한 경기를 독립적으로 치른다고 가정해 승률을 추정한 범위입니다. 상대나 덱 구성이 바뀌면 실제 승률도 달라질 수 있습니다.")}</p>
    </details>;
}
