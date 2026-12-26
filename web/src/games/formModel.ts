// 경기 입력 → 서버 payload 변환·검증 (데스크톱 `detail_form.py`의 `values()`와
// 동일한 규칙, spec §7). React 폼과 분리해 단위 테스트 가능하게 한다.

import { bundledThemes, parseDeck } from "../decks/deckSelection";
import type { ScoreInputMode } from "../settings/webSettings";
import { STANDING_KIND_LABELS } from "./labels";
import { RankStanding } from "./rank";
import type {
    EndReason,
    Game,
    GameMode,
    GamePayload,
    Result,
    StandingKind,
    TurnOrder,
} from "./types";

export interface RankValue {
    tier: string;
    division: number;
}

export function sameRank(a: RankValue | null | undefined, b: RankValue | null | undefined) {
    return a?.tier === b?.tier && a?.division === b?.division;
}

export interface GameFormState {
    mode: GameMode | null;
    result: Result | null;
    turnOrder: TurnOrder;
    myDeck: string;
    oppDeck: string;
    turns: number;
    endReason: EndReason | null;
    note: string;
    original?: Readonly<Game>;
    memoEnabled: boolean;
    scoreInputMode: ScoreInputMode;
    // 편집 모드: 전/후 값을 직접 입력한다 (데스크톱 `_editing`).
    editing: boolean;
    // 점수 모드
    scoreBase: number;
    scoreBeforeInput: string;
    scoreDelta: string;
    scoreAfter: string;
    // 레이팅 모드
    ratingBase: number | null;
    ratingBeforeInput: string;
    ratingDelta: string;
    ratingAfter: string;
    // 랭크 모드
    rankBefore: RankValue | null;
    rankAfter: RankValue | null;
    playedAt: string;
    timezoneOffsetMinutes: number | null;
}

export interface GameFormResult {
    payload?: GamePayload;
    error?: string;
    checkStanding?: boolean;
}

/** 기준이 그대로면 null을 반환한다. 자동 입력값이 바뀐 경우에만 다시 확인받는다. */
export function rebaseDraft(draft: GameFormState, previous: GameFormState, next: GameFormState): GameFormState | null {
    if (previous.scoreBase === next.scoreBase && previous.ratingBase === next.ratingBase
        && sameRank(previous.rankBefore, next.rankBefore)) return null;
    return {
        ...draft, scoreBase: next.scoreBase, ratingBase: next.ratingBase,
        rankBefore: sameRank(draft.rankBefore, previous.rankBefore) ? next.rankBefore : draft.rankBefore,
        rankAfter: sameRank(draft.rankAfter, previous.rankAfter) ? next.rankAfter : draft.rankAfter,
    };
}

// Keep only changed fields when the user explicitly chooses a newer version.
export function changedEditFields(initial: GameFormState, fields: Partial<GameFormState>) {
    const changes = { ...fields };
    for (const key of Object.keys(fields) as (keyof GameFormState)[]) {
        if (key === "rankBefore" || key === "rankAfter") {
            if (sameRank(initial[key], fields[key])) delete changes[key];
        } else if (initial[key] === fields[key]) delete changes[key];
    }
    return changes;
}

function parseIntOrNull(text: string, original?: number | null): number | null {
    const trimmed = text.trim();
    // A calculated value can exceed the manual entry range. Preserve it when
    // editing another field, just like the desktop form.
    if (original != null && trimmed === String(original)) return original;
    if (!/^\d+$/.test(trimmed)) {
        return null;
    }
    const value = Number(trimmed);
    // 데스크톱 `_int_line`의 QIntValidator(0, 9999999)와 동일 범위.
    if (!Number.isInteger(value) || value < 0 || value > 9_999_999) {
        return null;
    }
    return value;
}

export function buildGamePayload(state: GameFormState, decks: string[] = bundledThemes): GameFormResult {
    const { myDeck, oppDeck } = state;
    const themes = new Set(decks);
    if (!parseDeck(myDeck, themes).length || !parseDeck(oppDeck, themes).length) {
        return { error: "내 덱 / 상대 덱을 후보에서 정확히 선택하세요" };
    }
    if (!/^(?!0000)\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(state.playedAt)
        || !Number.isFinite(Date.parse(state.playedAt + "Z"))
        || new Date(state.playedAt + "Z").toISOString().slice(0, 19) !== state.playedAt) {
        return { error: "경기 시각이 올바르지 않습니다." };
    }
    if (state.mode === null) {
        return { error: "모드를 선택하세요" };
    }
    if (state.result === null) {
        return { error: "승/패를 선택하세요" };
    }
    if (!state.mode.play_context_id) {
        return { error: "선택한 모드의 경기 문맥이 없습니다." };
    }

    const original = state.editing ? state.original : undefined;
    const unchangedTurns = original && state.turns === (original.turns ?? 1);
    if (!unchangedTurns && (!Number.isInteger(state.turns) || state.turns < 1 || state.turns > 99)) {
        return { error: "소요 턴은 1~99 사이의 정수로 입력하세요." };
    }
    const note = original && state.note === (original.note ?? "") ? original.note : state.note.trim();
    const payload: GamePayload = {
        played_at: state.playedAt,
        result: state.result,
        turn_order: state.turnOrder,
        my_deck: myDeck,
        opp_deck: oppDeck,
        turns: unchangedTurns ? original.turns : state.turns,
        end_reason: state.endReason,
        note: state.memoEnabled ? note : "",
        play_context_id: state.mode.play_context_id,
        standing_kind: state.mode.standing_kind,
        timezone_offset_minutes: state.timezoneOffsetMinutes,
    };

    const kind: StandingKind = state.mode.standing_kind;
    if (kind === "event_points") {
        const result = buildEventPoints(payload, state);
        if (result.error) {
            return result;
        }
    } else if (kind === "rank") {
        const result = buildRank(payload, state);
        if (result.error) {
            return result;
        }
    } else {
        const result = buildRating(payload, state);
        if (result.error) {
            return result;
        }
    }
    return { payload };
}

// null retains a missing original. undefined means the edited input is invalid.
function editedNumber(text: string, original: number | null | undefined) {
    if (original === null && text === "") return null;
    return parseIntOrNull(text, original) ?? undefined;
}

function buildEventPoints(
    payload: GamePayload,
    state: GameFormState,
): GameFormResult {
    if (state.editing) {
        const before = editedNumber(state.scoreBeforeInput, state.original?.event_points_before);
        const after = editedNumber(state.scoreAfter, state.original?.event_points_after);
        if (before === undefined || after === undefined) {
            return { error: "경기 전/후 점수를 입력하세요" };
        }
        payload.event_points_before = before;
        payload.event_points_after = after;
        return {};
    }
    if (state.scoreInputMode === "delta") {
        const delta = parseIntOrNull(state.scoreDelta);
        if (delta === null) {
            return { error: "점수 변동폭을 입력하세요" };
        }
        const before = state.scoreBase;
        const after = state.result === "win" ? before + delta : before - delta;
        // 서버 CHECK(event_points_after >= 0)를 미리 차단한다.
        if (after < 0) {
            return { error: "경기 후 점수는 0 이상이어야 합니다.", checkStanding: true };
        }
        payload.event_points_before = before;
        payload.event_points_after = after;
    } else {
        const after = parseIntOrNull(state.scoreAfter);
        if (after === null) {
            return { error: "경기 후 점수를 입력하세요" };
        }
        payload.event_points_before = state.scoreBase;
        payload.event_points_after = after;
    }
    return {};
}

function buildRating(
    payload: GamePayload,
    state: GameFormState,
): GameFormResult {
    if (state.editing) {
        const before = editedNumber(state.ratingBeforeInput, state.original?.rating_before);
        const after = editedNumber(state.ratingAfter, state.original?.rating_after);
        if (before === undefined || after === undefined) {
            return { error: "경기 전/후 레이팅을 입력하세요" };
        }
        payload.rating_before = before;
        payload.rating_after = after;
        return {};
    }
    const before = state.ratingBase ?? parseIntOrNull(state.ratingBeforeInput);
    if (before === null) {
        return { error: "경기 전 레이팅을 입력하세요", checkStanding: true };
    }
    if (state.scoreInputMode === "delta") {
        const delta = parseIntOrNull(state.ratingDelta);
        if (delta === null) {
            return { error: "레이팅 변동폭을 입력하세요" };
        }
        const after = state.result === "win" ? before + delta : before - delta;
        payload.rating_before = before;
        payload.rating_after = after;
    } else {
        const after = parseIntOrNull(state.ratingAfter);
        if (after === null) {
            return { error: "경기 후 레이팅을 입력하세요" };
        }
        payload.rating_before = before;
        payload.rating_after = after;
    }
    return {};
}

function buildRank(payload: GamePayload, state: GameFormState): GameFormResult {
    if (state.rankBefore === null || state.rankAfter === null) {
        return { error: "랭크를 선택하세요" };
    }
    payload.rank_tier_before = state.rankBefore.tier;
    payload.rank_division_before = state.rankBefore.division;
    payload.rank_tier_after = state.rankAfter.tier;
    payload.rank_division_after = state.rankAfter.division;
    return {};
}

/** 랭크 빠른 변동(변동 없음/승급/강등) 계산 (데스크톱 `_RankPanel._apply_quick`). */
export function applyRankQuick(
    before: RankValue | null,
    action: "same" | "up" | "down",
): RankValue | null {
    if (before === null) {
        return null;
    }
    const standing = new RankStanding(before.tier, before.division);
    if (action === "up") {
        const after = standing.promoted();
        return { tier: after.tier, division: after.division };
    }
    if (action === "down") {
        const after = standing.demoted();
        return { tier: after.tier, division: after.division };
    }
    return before;
}

/** 게임의 play_context_id와 일치하는 활성 모드를 찾는다. 없으면 null. */
export function findModeForGame(
    modes: GameMode[],
    game: Game,
): GameMode | null {
    return (
        modes.find((mode) => mode.play_context_id === game.play_context_id) ??
        null
    );
}

/** 비활성/삭제된 모드의 게임도 편집할 수 있게 합성 모드를 만든다. */
export function syntheticModeForGame(game: Game): GameMode {
    const kind: StandingKind = game.standing_kind ?? "event_points";
    return {
        id: game.play_context_id ?? "legacy",
        standing_kind: kind,
        display_name: STANDING_KIND_LABELS[kind] ?? "기록",
        play_context_id: game.play_context_id,
        sort_order: 0,
        is_active: false,
        season_label: null,
    };
}

/** 기존 게임을 편집용 폼 상태로 변환한다 (데스크톱 `set_values`와 동일). */
export function gameToFormState(
    game: Game,
    mode: GameMode | null,
    settings: { memo_enabled: boolean; score_input_mode: ScoreInputMode },
): GameFormState {
    const rankBefore =
        game.rank_tier_before !== null && game.rank_division_before !== null
            ? {
                  tier: game.rank_tier_before,
                  division: game.rank_division_before,
              }
            : null;
    const rankAfter =
        game.rank_tier_after !== null && game.rank_division_after !== null
            ? { tier: game.rank_tier_after, division: game.rank_division_after }
            : null;
    return {
        mode,
        result: game.result,
        turnOrder: game.turn_order,
        myDeck: game.my_deck ?? "",
        oppDeck: game.opp_deck ?? "",
        turns: game.turns ?? 1,
        endReason: game.end_reason,
        note: game.note ?? "",
        original: game,
        // 편집 다이얼로그는 메모 설정과 무관하게 항상 메모를 보여주고 보존한다
        // (데스크톱 EditDialog는 set_memo_enabled를 호출하지 않음).
        memoEnabled: true,
        scoreInputMode: settings.score_input_mode,
        editing: true,
        scoreBase: game.event_points_before ?? 0,
        scoreBeforeInput:
            game.event_points_before !== null
                ? String(game.event_points_before)
                : "",
        scoreDelta: "",
        scoreAfter:
            game.event_points_after !== null
                ? String(game.event_points_after)
                : "",
        ratingBase: game.rating_before ?? null,
        ratingBeforeInput:
            game.rating_before !== null ? String(game.rating_before) : "",
        ratingDelta: "",
        ratingAfter:
            game.rating_after !== null ? String(game.rating_after) : "",
        rankBefore,
        rankAfter,
        playedAt: game.played_at,
        timezoneOffsetMinutes: game.timezone_offset_minutes,
    };
}
