// 경기 상세 입력 폼 (데스크톱 `detail_form.py`와 동일, spec §7).
// 공통 필드(선후공·덱·턴·종료·메모) + 모드별 상태 입력(점수/랭크/레이팅).

import { useEffect, useState, type KeyboardEvent } from "react";
import type { GameFormState, RankValue } from "../../games/formModel";
import type { EndReason, TurnOrder } from "../../games/types";
import { matchesDeckSearch } from "../../i18n/deckTranslations";
import { formatNumber } from "../../i18n/format";
import { endReasonLabel, turnOrderLabel } from "../../i18n/messages";
import { useI18n } from "../../i18n/useI18n";
import { RankPanel } from "./RankPanel";
import "./record.css";

export interface GameDetailFormProps {
    state: GameFormState;
    decks: string[];
    onChange(patch: Partial<GameFormState>): void;
}

const TURN_ORDERS: TurnOrder[] = ["first", "second"];
const END_REASONS: EndReason[] = [
    "regular",
    "surrender",
    "timeout",
    "disconnect",
];

export function GameDetailForm({
    state,
    decks,
    onChange,
}: GameDetailFormProps) {
    const { language, t } = useI18n();
    const kind = state.mode?.standing_kind ?? null;

    return (
        <div className="stack">
            <section
                className="section-surface"
                aria-labelledby="progress-title"
            >
                <h2 id="progress-title" className="section-surface__title">
                    {t("진행 정보")}
                </h2>
                <div className="field-row">
                    <span className="field__label">{t("선/후공")}</span>
                    <div
                        className="segmented"
                        role="group"
                        aria-label={t("선/후공")}
                    >
                        {TURN_ORDERS.map((value) => (
                            <button
                                key={value}
                                type="button"
                                className={
                                    state.turnOrder === value
                                        ? "segmented__button segmented__button--active"
                                        : "segmented__button"
                                }
                                aria-pressed={state.turnOrder === value}
                                onClick={() => onChange({ turnOrder: value })}
                            >
                                {turnOrderLabel(value, language)}
                            </button>
                        ))}
                    </div>
                </div>
                <div className="field">
                    <label className="field__label" htmlFor="turns-input">
                        {t("소요 턴")}
                    </label>
                    <input
                        id="turns-input"
                        type="number"
                        min={1}
                        max={99}
                        inputMode="numeric"
                        value={state.turns}
                        onChange={(event) =>
                            onChange({ turns: Number(event.target.value) || 1 })
                        }
                    />
                </div>
            </section>

            <section className="section-surface" aria-labelledby="decks-title">
                <h2 id="decks-title" className="section-surface__title">
                    {t("덱")}
                </h2>
                <DeckField
                    id="my-deck"
                    label={t("내 덱")}
                    value={state.myDeck}
                    decks={decks}
                    onChange={(value) => onChange({ myDeck: value })}
                />
                <DeckField
                    id="opp-deck"
                    label={t("상대 덱")}
                    value={state.oppDeck}
                    decks={decks}
                    onChange={(value) => onChange({ oppDeck: value })}
                />
            </section>

            <section className="section-surface" aria-labelledby="reason-title">
                <h2 id="reason-title" className="section-surface__title">
                    {t("종료 방식")}
                </h2>
                <div
                    className="segmented segmented--grid-2"
                    role="group"
                    aria-label={t("종료 방식")}
                >
                    {END_REASONS.map((value) => (
                        <button
                            key={value}
                            type="button"
                            className={
                                state.endReason === value
                                    ? "segmented__button segmented__button--active"
                                    : "segmented__button"
                            }
                            aria-pressed={state.endReason === value}
                            onClick={() => onChange({ endReason: value })}
                        >
                            {endReasonLabel(value, language)}
                        </button>
                    ))}
                </div>
            </section>

            <section
                className="section-surface"
                aria-labelledby="standing-title"
            >
                <h2 id="standing-title" className="section-surface__title">
                    {t("모드 상태")}
                </h2>
                {kind === "rank" ? (
                    <RankPanel
                        before={state.rankBefore}
                        after={state.rankAfter}
                        onBeforeChange={(value: RankValue) =>
                            onChange({ rankBefore: value })
                        }
                        onAfterChange={(value: RankValue) =>
                            onChange({ rankAfter: value })
                        }
                    />
                ) : kind === "rating" ? (
                    <RatingPanel state={state} onChange={onChange} />
                ) : (
                    <ScorePanel state={state} onChange={onChange} />
                )}
            </section>

            {state.memoEnabled ? (
                <section
                    className="section-surface"
                    aria-labelledby="note-title"
                >
                    <h2 id="note-title" className="section-surface__title">
                        {t("메모")}
                    </h2>
                    <textarea
                        aria-label={t("메모 (선택)")}
                        placeholder={t("메모 (선택)")}
                        rows={2}
                        value={state.note}
                        onChange={(event) =>
                            onChange({ note: event.target.value })
                        }
                    />
                </section>
            ) : null}
        </div>
    );
}

function DeckField({
    id,
    label,
    value,
    decks,
    onChange,
}: {
    id: string;
    label: string;
    value: string;
    decks: string[];
    onChange(value: string): void;
}) {
    const { formatDeck, t } = useI18n();
    const [expanded, setExpanded] = useState(false);
    const [query, setQuery] = useState<string | null>(null);
    const [activeDeck, setActiveDeck] = useState<string | null>(null);
    const listId = `${id}-options`;
    const baseDecks = decks.length > 0 ? decks : ["기타"];
    // 목록에서 사라진 덱도 기존 기록에서는 표시하고 다시 선택할 수 있다.
    const candidates = value && !baseDecks.includes(value) ? [value, ...baseDecks] : baseDecks;
    const options = query?.trim()
        ? candidates.filter((deck) => matchesDeckSearch(deck, query))
        : value ? [...candidates, ""] : candidates;
    const activeIndex = activeDeck === null ? -1 : options.indexOf(activeDeck);
    const activeId = activeIndex < 0 ? undefined : `${listId}-${activeIndex}`;

    useEffect(() => {
        if (activeId) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
    }, [activeId]);

    function close() {
        setExpanded(false);
        setQuery(null);
        setActiveDeck(null);
    }

    function choose(deck: string) {
        onChange(deck);
        close();
    }

    function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
        // IME로 글자를 확정하는 Enter는 덱 선택에 사용하지 않는다.
        if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;

        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            const down = event.key === "ArrowDown";
            const index = activeIndex < 0
                ? (down ? 0 : options.length - 1)
                : Math.max(0, Math.min(options.length - 1, activeIndex + (down ? 1 : -1)));
            setExpanded(true);
            setActiveDeck(options[index] ?? null);
        } else if (expanded && event.key === "Enter") {
            event.preventDefault();
            if (activeIndex >= 0) choose(options[activeIndex]);
        } else if (expanded && event.key === "Escape") {
            event.preventDefault();
            close();
        }
    }

    return (
        <div className="field">
            <label className="field__label" htmlFor={id}>
                {label}
            </label>
            <div className="deck-combo">
                <input
                    className="deck-combo__input"
                    id={id}
                    type="text"
                    role="combobox"
                    aria-autocomplete="list"
                    aria-expanded={expanded}
                    aria-controls={listId}
                    aria-activedescendant={activeId}
                    autoComplete="off"
                    spellCheck={false}
                    placeholder={t("덱 이름 또는 별칭")}
                    value={query ?? (value ? formatDeck(value) : "")}
                    onFocus={(event) => event.currentTarget.select()}
                    onClick={(event) => {
                        if (!expanded) event.currentTarget.select();
                        setExpanded(true);
                    }}
                    onBlur={close}
                    onChange={(event) => {
                        setQuery(event.target.value);
                        setExpanded(true);
                        setActiveDeck(null);
                    }}
                    onKeyDown={handleKeyDown}
                />
                <svg className="deck-combo__chevron" aria-hidden="true" viewBox="0 0 16 16">
                    <path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" />
                </svg>
                <div className="deck-combo__popup" hidden={!expanded}>
                    <div id={listId} role="listbox" aria-label={label}>
                        {expanded && options.map((deck, index) => (
                            <button
                                className="deck-combo__option"
                                key={deck}
                                id={`${listId}-${index}`}
                                type="button"
                                role="option"
                                tabIndex={-1}
                                aria-selected={deck === value}
                                data-active={index === activeIndex}
                                onMouseDown={(event) => event.preventDefault()}
                                onClick={() => choose(deck)}
                            >
                                {deck ? formatDeck(deck) : t("선택 안 함")}
                            </button>
                        ))}
                    </div>
                    {expanded && options.length === 0 ? (
                        <p className="deck-combo__empty field-hint" role="status">{t("일치하는 덱이 없습니다.")}</p>
                    ) : null}
                </div>
            </div>
        </div>
    );
}

function ScorePanel({
    state,
    onChange,
}: {
    state: GameFormState;
    onChange(patch: Partial<GameFormState>): void;
}) {
    const { language, t } = useI18n();
    if (state.editing) {
        return (
            <div className="stack">
                <div className="field">
                    <label className="field__label" htmlFor="score-before">
                        {t("경기 전 점수")}
                    </label>
                    <input
                        id="score-before"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.scoreBeforeInput}
                        onChange={(event) =>
                            onChange({ scoreBeforeInput: event.target.value })
                        }
                    />
                </div>
                <div className="field">
                    <label className="field__label" htmlFor="score-after">
                        {t("경기 후 점수")}
                    </label>
                    <input
                        id="score-after"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.scoreAfter}
                        onChange={(event) =>
                            onChange({ scoreAfter: event.target.value })
                        }
                    />
                </div>
            </div>
        );
    }
    const delta = state.scoreInputMode === "delta";
    return (
        <div className="stack">
            <div className="field-row">
                <span className="field__label">{t("경기 전 점수")}</span>
                <span className="readonly-value">
                    {formatNumber(state.scoreBase, language)}
                </span>
            </div>
            {delta ? (
                <div className="field">
                    <label className="field__label" htmlFor="score-delta">
                        {t("점수 변동폭")}
                    </label>
                    <input
                        id="score-delta"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.scoreDelta}
                        onChange={(event) =>
                            onChange({ scoreDelta: event.target.value })
                        }
                    />
                    <DeltaPreview
                        before={state.scoreBase}
                        delta={state.scoreDelta}
                        result={state.result}
                    />
                </div>
            ) : (
                <div className="field">
                    <label className="field__label" htmlFor="score-after">
                        {t("경기 후 점수")}
                    </label>
                    <input
                        id="score-after"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.scoreAfter}
                        onChange={(event) =>
                            onChange({ scoreAfter: event.target.value })
                        }
                    />
                </div>
            )}
        </div>
    );
}

function RatingPanel({
    state,
    onChange,
}: {
    state: GameFormState;
    onChange(patch: Partial<GameFormState>): void;
}) {
    const { language, t } = useI18n();
    if (state.editing) {
        return (
            <div className="stack">
                <div className="field">
                    <label className="field__label" htmlFor="rating-before">
                        {t("경기 전 레이팅")}
                    </label>
                    <input
                        id="rating-before"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.ratingBeforeInput}
                        onChange={(event) =>
                            onChange({ ratingBeforeInput: event.target.value })
                        }
                    />
                </div>
                <div className="field">
                    <label className="field__label" htmlFor="rating-after">
                        {t("경기 후 레이팅")}
                    </label>
                    <input
                        id="rating-after"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.ratingAfter}
                        onChange={(event) =>
                            onChange({ ratingAfter: event.target.value })
                        }
                    />
                </div>
            </div>
        );
    }
    const delta = state.scoreInputMode === "delta";
    const beforeEditable = state.ratingBase === null;
    const before = state.ratingBase ?? parseNumber(state.ratingBeforeInput);
    return (
        <div className="stack">
            {beforeEditable ? (
                <div className="field">
                    <label className="field__label" htmlFor="rating-before">
                        {t("경기 전 레이팅")}
                    </label>
                    <input
                        id="rating-before"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.ratingBeforeInput}
                        onChange={(event) =>
                            onChange({ ratingBeforeInput: event.target.value })
                        }
                    />
                </div>
            ) : (
                <div className="field-row">
                    <span className="field__label">{t("경기 전 레이팅")}</span>
                    <span className="readonly-value">
                        {state.ratingBase === null ? "—" : formatNumber(state.ratingBase, language)}
                    </span>
                </div>
            )}
            {delta ? (
                <div className="field">
                    <label className="field__label" htmlFor="rating-delta">
                        {t("레이팅 변동폭")}
                    </label>
                    <input
                        id="rating-delta"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.ratingDelta}
                        onChange={(event) =>
                            onChange({ ratingDelta: event.target.value })
                        }
                    />
                    <DeltaPreview
                        before={before}
                        delta={state.ratingDelta}
                        result={state.result}
                    />
                </div>
            ) : (
                <div className="field">
                    <label className="field__label" htmlFor="rating-after">
                        {t("경기 후 레이팅")}
                    </label>
                    <input
                        id="rating-after"
                        type="number"
                        min={0}
                        inputMode="numeric"
                        value={state.ratingAfter}
                        onChange={(event) =>
                            onChange({ ratingAfter: event.target.value })
                        }
                    />
                </div>
            )}
        </div>
    );
}

function DeltaPreview({
    before,
    delta,
    result,
}: {
    before: number | null;
    delta: string;
    result: "win" | "lose" | null;
}) {
    const { language, t } = useI18n();
    const parsed = parseNumber(delta);
    if (parsed === null || result === null || before === null) {
        return null;
    }
    const after = result === "win" ? before + parsed : before - parsed;
    return (
        <p className="field-hint" aria-live="polite">
            {t("경기 후: {after}", { after: formatNumber(after, language) })}
        </p>
    );
}

function parseNumber(text: string): number | null {
    const trimmed = text.trim();
    if (!trimmed) {
        return null;
    }
    const value = Number(trimmed);
    return Number.isFinite(value) ? value : null;
}
