// enum 값 ↔ 다국어 라벨 (데스크톱 `enums.py`와 동일).

import { formatNumber } from "../i18n/format";
import { rankTierLabel, translateMessage } from "../i18n/messages";
import { parseUiLanguage, type UiLanguage } from "../settings/webSettings";
import type { Game } from "./types";

export const RESULT_LABELS: Readonly<Record<string, string>> = {
    win: "승",
    lose: "패",
};

export const TURN_ORDER_LABELS: Readonly<Record<string, string>> = {
    first: "선공",
    second: "후공",
};

export const END_REASON_LABELS: Readonly<Record<string, string>> = {
    regular: "정규 결착",
    surrender: "서렌",
    timeout: "시간 제한",
    disconnect: "연결 두절",
};

export const STANDING_KIND_LABELS: Readonly<Record<string, string>> = {
    rank: "랭크",
    rating: "레이팅",
    event_points: "점수전",
};

export function label(
    mapping: Readonly<Record<string, string>>,
    value: string | null | undefined,
    fallback = "—",
    language: UiLanguage | string | undefined = "ko",
): string {
    if (value === null || value === undefined) {
        return fallback;
    }
    const base = mapping[value] ?? value;
    return translateMessage(base, language);
}

/** 모드별 전후 상태 변화를 사람이 읽는 문자열로 표시한다 (spec §5.3). */
export function formatStandingChange(
    game: Game,
    language: UiLanguage | string | undefined = "ko",
): string {
    const kind = game.standing_kind;
    const locale = parseUiLanguage(language);
    if (kind === "event_points") {
        const before = game.event_points_before;
        const after = game.event_points_after;
        if (before === null || after === null) {
            return "—";
        }
        return `${formatNumber(before, locale)} → ${formatNumber(after, locale)}`;
    }
    if (kind === "rating") {
        const before = game.rating_before;
        const after = game.rating_after;
        if (before === null || after === null) {
            return "—";
        }
        return `${formatNumber(before, locale)} → ${formatNumber(after, locale)}`;
    }
    if (kind === "rank") {
        const beforeTier = game.rank_tier_before;
        const beforeDivision = game.rank_division_before;
        const afterTier = game.rank_tier_after;
        const afterDivision = game.rank_division_after;
        if (
            beforeTier === null ||
            afterTier === null ||
            beforeDivision === null ||
            afterDivision === null
        ) {
            return "—";
        }
        const before = `${rankTierLabel(beforeTier, locale)} ${formatNumber(beforeDivision, locale)}`;
        const after = `${rankTierLabel(afterTier, locale)} ${formatNumber(afterDivision, locale)}`;
        return before === after
            ? translateMessage("{before} 유지", language, { before })
            : `${before} → ${after}`;
    }
    return "—";
}
