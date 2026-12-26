import { memo, useCallback, useMemo, useState, useSyncExternalStore } from "react";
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

// Follow the breakpoint of the stats filters. Mount just one set of split
// rates per row, even on a table with hundreds of different deck combinations.
const compactView = window.matchMedia("(max-width: 700px)");
function watchLayout(notify: () => void) {
    compactView.addEventListener("change", notify);
    return () => compactView.removeEventListener("change", notify);
}
const isCompact = () => compactView.matches;

const ResultRow = memo(function ResultRow({ row, themes, split, compact, selected, choose }: {
    row: Group; themes: ReadonlySet<string>; split: boolean; compact: boolean; selected: boolean; choose?(deck: string): void;
}) {
    const { formatDeck, t } = useI18n();
    const { deck, summary } = row;
    const [expanded, setExpanded] = useState(false);
    return <tr>
        <th scope="row">{choose ? <button type="button" aria-pressed={selected}
            onClick={() => choose(deck)}>{formatDeck(deck, themes)}</button> : formatDeck(deck, themes)}</th>
        <td>{t("{total}판 {wins}승 {losses}패", { total: summary.games, wins: summary.wins, losses: summary.games - summary.wins })}</td>
        <td>
            <Measure summary={summary} field="overall" />
            {split && compact && <details className="compact-rate" open={expanded}
                onToggle={e => setExpanded(e.currentTarget.open)}>
                <summary>{t("선공")} / {t("후공")}</summary>
                {expanded && <>
                    {t("선공")} <Measure summary={summary} field="first" />
                    {t("후공")} <Measure summary={summary} field="second" />
                </>}
            </details>}
        </td>
        {split && !compact && <><td><Measure summary={summary} field="first" /></td>
            <td><Measure summary={summary} field="second" /></td></>}
    </tr>;
});

function Results({ title, rows, themes, split, selected, choose }: {
    title: string; rows: Group[]; themes: ReadonlySet<string>; split: boolean; selected?: string; choose?(deck: string): void;
}) {
    const { t } = useI18n();
    const compact = useSyncExternalStore(watchLayout, isCompact);
    return <section className="section-surface">
        <h2 className="section-surface__title">{title}</h2>
        <table className="matchup-table">
            <thead><tr><th>{t("덱")}</th><th>{t("전적")}</th><th>{t("승률")}</th>
                {split && !compact && <><th>{t("선공 승률")}</th><th>{t("후공 승률")}</th></>}
            </tr></thead>
            <tbody>{rows.map(row => <ResultRow key={row.deck} row={row} themes={themes} split={split}
                compact={compact} selected={selected === row.deck} choose={choose} />)}</tbody>
        </table>
    </section>;
}

export function DeckAnalysis({ pairs, filters, update: setFilters, decks }: {
    pairs: Pair[]; filters: Filters; update(next: Filters): void; decks: string[];
}) {
    const { t, formatDeck } = useI18n();
    const [selected, setSelected] = useState("");
    const choose = useCallback((deck: string) => setSelected(current => current === deck ? "" : deck), []);
    function update(next: Filters) {
        setSelected("");
        setFilters(next);
    }
    const themes = useMemo(() => new Set(decks), [decks]);
    const select = useMemo(() => indexPairs(pairs, themes), [pairs, themes]);
    const rows = useMemo(() => select(filters.mine, filters.opponent, filters.order), [select, filters]);
    const focus = rows.mine.find(row => row.deck === selected);
    const opponents = useMemo(() => rows.opponentsFor(focus?.deck ?? ""), [rows, focus]);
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
            <Results themes={themes} title={t("내 덱별 성적")} rows={rows.mine} split={!filters.order}
                selected={selected} choose={choose} />
            {focus && <div className="stats-actions">
                <strong>{formatDeck(focus.deck, themes)} · {t("{n}판", { n: focus.summary.games })}</strong>
                <button type="button" onClick={() => setSelected("")}>{t("선택 해제")}</button>
            </div>}
            <Results themes={themes} title={t("상대 덱별 매치업")} rows={opponents} split={!filters.order} />
        </> : <p>{t("이 조건에 해당하는 기록이 없습니다.")}</p>}
    </>;
}
