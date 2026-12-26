import { streaks, type Season, type TopDeck } from "../../games/analytics";
import { useI18n } from "../../i18n/useI18n";
import { CompareRow, Metrics } from "./Metrics";

function TopList({ rows, decks }: { rows: TopDeck[]; decks: string[] }) {
    const { t, formatDeck } = useI18n();
    return rows.length ? <>{rows.map(row => <div key={row.deck}>
        {formatDeck(row.deck, decks)} · {t("{n}판", { n: row.games })}
    </div>)}</> : <>—</>;
}

export function SeasonComparison({ a, b, decks }: { a: Season; b: Season; decks: string[] }) {
    const { t } = useI18n();
    const left = a.summary, right = b.summary;
    const sa = streaks(a.outcomes), sb = streaks(b.outcomes);
    function count(label: string, x: number, y: number, length = false) {
        const change = y - x;
        return <CompareRow label={label} left={length && !left.games ? "—" : x}
            right={length && !right.games ? "—" : y}
            delta={length && (!left.games || !right.games) ? "—" : (change > 0 ? "+" : "") + change} />;
    }
    return <div role="table" aria-label={t("시즌 비교")} className="comparison">
        <CompareRow label={t("지표")} left="A" right="B" delta={t("변화")} />
        {count(t("경기"), left.games, right.games)}
        {count(t("승"), left.wins, right.wins)}
        {count(t("패"), left.games - left.wins, right.games - right.wins)}
        <Metrics a={left} b={right} />
        {count(t("최다 연승"), sa.longestWin, sb.longestWin, true)}
        {count(t("최다 연패"), sa.longestLoss, sb.longestLoss, true)}
        <CompareRow label={t("최다 사용 덱")} left={<TopList decks={decks} rows={a.top_my} />} right={<TopList decks={decks} rows={b.top_my} />} />
        <CompareRow label={t("최다 상대 덱")} left={<TopList decks={decks} rows={a.top_opp} />} right={<TopList decks={decks} rows={b.top_opp} />} />
    </div>;
}
