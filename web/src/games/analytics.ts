import { byCodePoint, parseDeck, type ThemeKeys } from "../decks/deckSelection";
import type { GameMode, Result, StandingKind, TurnOrder } from "./types";

export const windows = [10, 20, 50, 100] as const;
export const defaultWindow: typeof windows[number] = 20;
export const fields = ["overall", "first", "second", "turns"] as const;
export type Field = typeof fields[number];
export interface Summary {
    games: number;
    wins: number;
    first_games: number;
    first_wins: number;
    second_games: number;
    second_wins: number;
    turns_sum: number;
    turns_count: number;
}
interface Recent { result: Result; turn_order: TurnOrder | null; turns: number | null }
export interface Pair {
    my_deck: string;
    opp_deck: string;
    turn_order: TurnOrder | null;
    games: number;
    wins: number;
}
interface Snapshot { snapshot_version: number; mode_id: string | null }
export interface Overview extends Snapshot {
    view: "overview";
    summary: Summary;
    outcomes: string;
    recent_rows: Recent[];
    series: {
        played_at: string;
        standing_kind: StandingKind;
        value: number | null;
        tier: string | null;
        division: number | null;
    }[];
}
export interface Decks extends Snapshot { view: "decks"; pairs: Pair[] }
export interface TopDeck { deck: string; games: number }
export interface Season {
    mode_id: string;
    summary: Summary;
    outcomes: string;
    top_my: TopDeck[];
    top_opp: TopDeck[];
}
export interface Available extends GameMode { games: number; last_played_at: string | null }
export interface Seasons extends Snapshot {
    view: "seasons";
    available: Available[];
    a?: Season;
    b?: Season;
}
export type Analysis = Overview | Decks | Seasons;

export function wilson(wins: number, games: number): [number, number] | null {
    if (wins < 0 || wins > games) throw new RangeError("Invalid sample");
    if (!games) return null;
    const z = 1.6448536269514722;
    const p = wins / games;
    const d = 1 + z ** 2 / games;
    const c = (p + z ** 2 / (2 * games)) / d;
    const h = z * Math.sqrt(p * (1 - p) / games + z ** 2 / (4 * games ** 2)) / d;
    return [Math.max(0, c - h), Math.min(1, c + h)];
}

export function decimal(numerator: number, denominator: number, signed = false): string {
    if (!denominator) return "—";
    const tenths = Math.floor((Math.abs(numerator) * 20 + denominator) / (2 * denominator));
    const sign = tenths ? (numerator < 0 ? "−" : signed ? "+" : "") : "";
    return sign + (tenths / 10).toFixed(1);
}

export function interval(wins: number, games: number): string {
    const limits = wilson(wins, games);
    return limits ? limits.map(x => (Math.round(x * 1000) / 10).toFixed(1)).join("–") + "%" : "—";
}

function empty(): Summary {
    return { games: 0, wins: 0, first_games: 0, first_wins: 0, second_games: 0,
        second_wins: 0, turns_sum: 0, turns_count: 0 };
}

function add(summary: Summary, games: number, wins: number, turn: TurnOrder | null) {
    summary.games += games;
    summary.wins += wins;
    if (turn === "first" || turn === "second") {
        summary[`${turn}_games`] += games;
        summary[`${turn}_wins`] += wins;
    }
}

export function sample(s: Summary, field: Field): [number, number] {
    if (field === "turns") return [s.turns_sum, s.turns_count];
    if (field === "overall") return [s.wins, s.games];
    return [s[`${field}_wins`], s[`${field}_games`]];
}

export function difference(a: Summary, b: Summary, field: Field): string {
    const [x, n] = sample(a, field);
    const [y, m] = sample(b, field);
    return decimal((y * n - x * m) * (field === "turns" ? 1 : 100), n * m, true);
}

export function summarize(rows: Recent[]): Summary {
    const summary = empty();
    for (const { result, turn_order, turns } of rows) {
        if (result !== "win" && result !== "lose") continue;
        add(summary, 1, Number(result === "win"), turn_order);
        if (turns !== null && Number.isInteger(turns) && turns >= 0) {
            summary.turns_sum += turns;
            summary.turns_count++;
        }
    }
    return summary;
}

export function streaks(outcomes: string) {
    let previous = "", length = 0, longestWin = 0, longestLoss = 0;
    for (const result of outcomes) {
        length = result === previous ? length + 1 : 1;
        previous = result;
        if (result === "W") longestWin = Math.max(longestWin, length);
        else longestLoss = Math.max(longestLoss, length);
    }
    return { previous, length, longestWin, longestLoss };
}

export function rollingWins(outcomes: string, window: number): number[] {
    if (window <= 0) throw new RangeError("Invalid window");
    const points: number[] = [];
    let wins = 0;
    for (let index = 0; index < outcomes.length; index++) {
        wins += Number(outcomes[index] === "W");
        if (index >= window) wins -= Number(outcomes[index - window] === "W");
        if (index + 1 >= window) points.push(wins);
    }
    return points;
}

export interface DeckFilter { deck: string; match: "exact" | "all" | "any" }
export const unrestricted: DeckFilter = { deck: "", match: "all" };
export interface Group { deck: string; summary: Summary }

export function indexPairs(pairs: Pair[], themes: ThemeKeys) {
    const catalog = "has" in themes ? themes : new Set(themes);
    const keys = new Map<string, Set<string>>();
    function decode(deck: string) {
        if (!keys.has(deck)) keys.set(deck, new Set(parseDeck(deck, catalog)));
        return keys.get(deck)!;
    }
    function predicate({ deck, match }: DeckFilter) {
        if (!deck) return () => true;
        if (match === "exact") return (key: string) => key === deck;
        const wanted = [...decode(deck)];
        return (key: string) => match === "any"
            ? wanted.some(item => decode(key).has(item))
            : wanted.length > 0 && wanted.every(item => decode(key).has(item));
    }
    function ordered(map: Map<string, Summary>): Group[] {
        return [...map].map(([deck, summary]) => ({ deck, summary }))
            .sort((a, b) => b.summary.games - a.summary.games || byCodePoint(a.deck, b.deck));
    }
    function accumulate(groups: Map<string, Summary>, key: string, row: Pair) {
        let summary = groups.get(key);
        if (!summary) {
            summary = empty();
            groups.set(key, summary);
        }
        add(summary, row.games, row.wins, row.turn_order);
    }
    return (mine: DeckFilter, opponent: DeckFilter, order: TurnOrder | "") => {
        const myMatch = predicate(mine), oppMatch = predicate(opponent);
        function aggregate(left?: Map<string, Summary>, focus?: string) {
            const right = new Map<string, Summary>();
            for (const row of pairs) {
                if ((focus && row.my_deck !== focus) || (order && row.turn_order !== order)
                    || !myMatch(row.my_deck) || !oppMatch(row.opp_deck)) continue;
                if (left) accumulate(left, row.my_deck, row);
                accumulate(right, row.opp_deck, row);
            }
            return ordered(right);
        }
        const left = new Map<string, Summary>();
        const opponents = aggregate(left);
        return {
            mine: ordered(left),
            opponent: opponents,
            opponentsFor: (deck: string) => deck ? aggregate(undefined, deck) : opponents,
        };
    };
}

export function seasonOptions(available: Available[], kind: StandingKind) {
    return available.filter(mode => mode.standing_kind === kind && mode.play_context_id)
        .sort((a, b) => Number(!!b.games) - Number(!!a.games)
            || (kind === "event_points" ? byCodePoint(b.last_played_at ?? "", a.last_played_at ?? "") : 0)
            || byCodePoint(b.id, a.id));
}
