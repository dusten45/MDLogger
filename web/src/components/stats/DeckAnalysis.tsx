import { useMemo, useState } from "react";
import { indexPairs, unrestricted, type DeckFilter, type Group, type Pair } from "../../games/analytics";
import type { TurnOrder } from "../../games/types";
import { useI18n } from "../../i18n/useI18n";
import { DeckField } from "../record/DeckField";
import { Measure } from "./Metrics";

export interface Filters { mine: DeckFilter; opponent: DeckFilter; order: TurnOrder | "" }

function Side({ id, label, filter, update, decks }: {
    id: string; label: string; filter: DeckFilter; update(next: DeckFilter): void; decks: string[];
}) {
    const { t } = useI18n();
    return <div className="stack">
        <DeckField id={id} label={label} value={filter.deck} decks={decks}
            onChange={deck => update({ ...filter, deck })} />
        <select aria-label={label + " · " + t("일치 방식")} value={filter.match}
            onChange={e => update({ ...filter, match: e.target.value as DeckFilter["match"] })}>
            <option value="exact">{t("정확히 일치")}</option>
            <option value="all">{t("테마 포함")} · {t("모두 포함(AND)")}</option>
            <option value="any">{t("테마 포함")} · {t("하나 이상 포함(OR)")}</option>
        </select>
    </div>;
}

function Results({ title, rows, split, selected, choose }: {
    title: string; rows: Group[]; split: boolean; selected?: string; choose?(deck: string): void;
}) {
    const { formatDeck, t } = useI18n();
    return <section className="section-surface">
        <h2 className="section-surface__title">{title}</h2>
        <table className="matchup-table">
            <thead><tr><th>{t("덱")}</th><th>{t("전적")}</th><th>{t("승률")}</th>
                {split && <><th className="split-rate">{t("선공 승률")}</th><th className="split-rate">{t("후공 승률")}</th></>}
            </tr></thead>
            <tbody>{rows.map(({ deck, summary }) => <tr key={deck}>
                <th scope="row">{choose ? <button type="button" aria-pressed={selected === deck}
                    onClick={() => choose(deck)}>{formatDeck(deck)}</button> : formatDeck(deck)}</th>
                <td>{t("{total}판 {wins}승 {losses}패", { total: summary.games, wins: summary.wins, losses: summary.games - summary.wins })}</td>
                <td>
                    <Measure summary={summary} field="overall" />
                    {split && <details className="compact-rate"><summary>{t("선공")} / {t("후공")}</summary>
                        {t("선공")} <Measure summary={summary} field="first" />
                        {t("후공")} <Measure summary={summary} field="second" />
                    </details>}
                </td>
                {split && <><td className="split-rate"><Measure summary={summary} field="first" /></td>
                    <td className="split-rate"><Measure summary={summary} field="second" /></td></>}
            </tr>)}</tbody>
        </table>
    </section>;
}

export function DeckAnalysis({ pairs, filters, update: setFilters, decks }: {
    pairs: Pair[]; filters: Filters; update(next: Filters): void; decks: string[];
}) {
    const { t, formatDeck } = useI18n();
    const [selected, setSelected] = useState("");
    function update(next: Filters) {
        setSelected("");
        setFilters(next);
    }
    const select = useMemo(() => indexPairs(pairs, decks), [pairs, decks]);
    const rows = useMemo(() => select(filters.mine, filters.opponent, filters.order), [select, filters]);
    const focus = rows.mine.find(row => row.deck === selected);
    const opponents = focus
        ? select({ deck: focus.deck, match: "exact" }, filters.opponent, filters.order).opponent
        : rows.opponent;
    const total = rows.mine.reduce((n, row) => n + row.summary.games, 0);
    return <>
        <div className="stats-sides">
            <Side id="stats-mine" label={t("내 덱")} filter={filters.mine} decks={decks}
                update={mine => update({ ...filters, mine })} />
            <Side id="stats-opponent" label={t("상대 덱")} filter={filters.opponent} decks={decks}
                update={opponent => update({ ...filters, opponent })} />
        </div>
        <div className="stats-actions">
            <select aria-label={t("선후공")} value={filters.order}
                onChange={e => update({ ...filters, order: e.target.value as Filters["order"] })}>
                <option value="">{t("전체")}</option>
                <option value="first">{t("선공")}</option>
                <option value="second">{t("후공")}</option>
            </select>
            <button type="button" onClick={() => update({ mine: unrestricted, opponent: unrestricted, order: "" })}>
                {t("필터 초기화")}</button>
            <strong aria-live="polite">{t("{n}판", { n: total })}</strong>
        </div>
        {total ? <>
            <Results title={t("내 덱별 성적")} rows={rows.mine} split={!filters.order}
                selected={selected} choose={deck => setSelected(deck === selected ? "" : deck)} />
            {focus && <div className="stats-actions">
                <strong>{formatDeck(focus.deck)} · {t("{n}판", { n: focus.summary.games })}</strong>
                <button type="button" onClick={() => setSelected("")}>{t("선택 해제")}</button>
            </div>}
            <Results title={t("상대 덱별 매치업")} rows={opponents} split={!filters.order} />
        </> : <p>{t("이 조건에 해당하는 기록이 없습니다.")}</p>}
    </>;
}
