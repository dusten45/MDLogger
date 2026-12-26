import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { classifyOperationError, formatOperationError, type OperationError } from "../i18n/errors";
import { formatDeckName } from "../i18n/deckTranslations";
import { formatPlayedAt } from "../i18n/format";
import { formatModeName } from "../i18n/modeNames";
import { resultLabel, translateMessage, turnOrderLabel } from "../i18n/messages";
import { useSettings } from "../settings/useSettings";
import { undoLatestGame, prepareCreate, type CreateAttempt, type RecordState } from "./gameApi";
import { writeGame } from "./gameWrites";
import { buildGamePayload, rebaseDraft, sameRank, type GameFormState } from "./formModel";
import { getLastUsedModeId, resolveInitialModeId, setLastUsedModeId } from "./modeSelection";
import type { SessionQueries } from "./sessionQueries";
import { RANK_DIVISION_MIN, RANK_TIERS } from "./rank";
import type { GameMode } from "./types";

type Message = { kind: "error" | "success"; text: string }
    | { kind: "error"; failure: OperationError };

const reviewStanding = "경기 전 상태가 바뀌었습니다. 확인 후 다시 저장하세요.";
const unavailableMode = "이 모드는 더 이상 기록할 수 없습니다. 모드를 다시 선택하세요.";

function sameMode(a: GameMode, b: GameMode | null) {
    return a.id === b?.id && a.play_context_id === b.play_context_id && a.standing_kind === b.standing_kind;
}

export function useRecordController(queries: SessionQueries) {
    const { isSessionCurrent } = useAuth();
    const { settings } = useSettings();
    const [modes, setModes] = useState<GameMode[]>([]);
    const [decks, setDecks] = useState(() => queries.cachedDecks());
    const [record, setRecord] = useState<RecordState | null>(null);
    const lastGame = record?.last_game;
    const [ready, setReady] = useState(false);
    const [attempt, setAttempt] = useState<CreateAttempt | null>(null);
    const pending = useRef<CreateAttempt | null>(null);
    const active = useRef(true);
    const isActive = useCallback(() => active.current && isSessionCurrent(), [isSessionCurrent]);
    const reading = useRef(0);
    const submitting = useRef(false);
    const settingsRef = useRef(settings);
    settingsRef.current = settings;
    const [draft, setForm] = useState<GameFormState>(emptyForm);
    // Settings may change on another tab while an unsaved record stays mounted.
    const form = attempt ? draft : {
        ...draft, memoEnabled: settings.memo_enabled, scoreInputMode: settings.score_input_mode,
    };
    const [baseline, setBaseline] = useState<GameFormState>(emptyForm);
    const formRef = useRef(form);
    formRef.current = form;
    const baselineRef = useRef(baseline);
    baselineRef.current = baseline;
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState<Message | null>(null);
    const confirmation = useRef<string | null>(null);
    const [loading, setLoading] = useState(true);
    const [visit, setVisit] = useState<{ fresh: boolean } | null>(null);
    const open = useCallback((fresh = false) => {
        // A submitted payload is immutable. Unsaved input can be rebased safely.
        if (pending.current || submitting.current) return;
        reading.current += 1;
        setLoading(!fresh && sameInput(formRef.current, baselineRef.current));
        setReady(false);
        setVisit({ fresh });
    }, []);

    useEffect(() => {
        active.current = true;
        return () => { active.current = false; reading.current += 1; };
    }, []);

    const applyRecord = useCallback((state: RecordState, mode: GameMode | null, reset: boolean) => {
        setRecord(state);
        setReady(true);
        const previous = baselineRef.current;
        const next = applyMode(previous, mode, state, settingsRef.current, reset);
        const rebased = reset ? null : rebaseDraft(formRef.current, previous, next);
        setBaseline(next);
        if (reset) setForm(next);
        else if (rebased) setForm(rebased);
        return rebased !== null;
    }, []);

    async function refreshRecord(reset: boolean) {
        const generation = ++reading.current;
        let state: RecordState;
        try {
            state = await queries.record(localDateString(new Date()), "fresh");
        } catch (error) {
            if (!isActive() || generation !== reading.current) return;
            throw error;
        }
        if (!isActive() || generation !== reading.current) return;
        return applyRecord(state, formRef.current.mode, reset);
    }

    useEffect(() => {
        if (!isActive() || !visit) return;
        let cancelled = false;
        const generation = ++reading.current;
        void queries.decks.read().then(rows => {
            if (isActive() && !cancelled) setDecks(rows);
        });
        Promise.all([
            queries.modes(false, visit.fresh),
            queries.record(localDateString(new Date()), visit.fresh ? "fresh" : "shared"),
        ])
            .then(([rows, state]) => {
                if (!isActive() || cancelled || generation !== reading.current) return;
                const modeRows = rows.filter(mode => mode.is_active && mode.play_context_id);
                setModes(modeRows);
                if (visit.fresh) confirmation.current = null;
                setMessage(confirmation.current ? { kind: "success", text: confirmation.current } : null);
                const current = formRef.current;
                const selected = modeRows.find(mode => sameMode(mode, current.mode));
                if (!sameInput(current, baselineRef.current)) {
                    const changed = applyRecord(state, current.mode, false);
                    if (!selected) setMessage({ kind: "error", text: unavailableMode });
                    else if (changed) setMessage({ kind: "error", text: reviewStanding });
                    return;
                }
                const initialId = resolveInitialModeId(modeRows, settingsRef.current.default_mode, getLastUsedModeId());
                const mode = visit.fresh && selected ? selected : modeRows.find((row) => row.id === initialId) ?? null;
                applyRecord(state, mode, true);
            })
            .catch(() => {
                if (isActive() && !cancelled && generation === reading.current) {
                    setMessage(confirmation.current
                        ? { kind: "success", text: `${confirmation.current} 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요.` }
                        : { kind: "error", text: visit.fresh
                            ? "최신 상태를 불러오지 못했습니다. 다시 시도하세요." : "기록 화면을 불러오지 못했습니다." });
                }
            })
            .finally(() => {
                if (isActive() && !cancelled && generation === reading.current) setLoading(false);
            });
        return () => { cancelled = true; };
    }, [visit, isActive, queries, applyRecord]);

    function selectMode(modeId: string) {
        if (!record || pending.current || submitting.current || !ready) return;
        const mode = modes.find((candidate) => candidate.id === modeId);
        if (!mode || sameMode(mode, form.mode)) return;
        if (hasTypedStanding(form, baseline) && !window.confirm(translateMessage(
            "모드를 바꾸면 입력한 점수, 레이팅, 랭크가 초기화됩니다. 계속할까요?", settingsRef.current.ui_language,
        ))) return;
        setMessage(null);
        // Reset only the mode-specific inputs in both copies. The rest of the
        // draft must still count as unsaved when returning to the record tab.
        setForm(applyMode(form, mode, record, settings, false));
        setBaseline(applyMode(baseline, mode, record, settings, false));
    }

    async function refreshAfterWrite(action: "save" | "undo") {
        setReady(false);
        confirmation.current = action === "save" ? "기록을 저장했습니다." : "마지막 기록을 취소했습니다.";
        setMessage({ kind: "success", text: confirmation.current });
        try {
            const reset = action === "save" || sameInput(formRef.current, baselineRef.current);
            if (await refreshRecord(reset)) {
                setMessage({ kind: "success", text: "마지막 기록을 취소했습니다. 작성 중인 경기의 새 기준값을 확인하세요." });
            }
        } catch {
            if (isActive()) setMessage({ kind: "success", text: action === "save"
                ? "기록은 저장했습니다. 최신 상태 조회에 실패했습니다. 새로고침 후 다음 기록을 입력하세요."
                : "기록은 취소했습니다. 최신 상태를 새로고침하세요." });
        }
    }

    async function handleSave() {
        if (!isActive() || submitting.current || (!ready && !pending.current)) return;
        confirmation.current = null;
        submitting.current = true;
        reading.current += 1;
        setSaving(true);
        setMessage(null);
        try {
            if (!pending.current) {
                if (form.mode && !modes.some(mode => sameMode(mode, form.mode))) {
                    setMessage({ kind: "error", text: unavailableMode });
                    return;
                }
                const now = new Date();
                const result = buildGamePayload({
                    ...form,
                    playedAt: localNaiveIso(now),
                    timezoneOffsetMinutes: -now.getTimezoneOffset(),
                }, decks);
                if (result.error && !result.checkStanding) {
                    setMessage({ kind: "error", text: result.error });
                    return;
                }
                // Only a new create checks its basis. A retry must reuse the exact request.
                try {
                    const changed = await refreshRecord(false);
                    if (changed === undefined || !isActive()) return;
                    if (changed) {
                        setMessage({ kind: "error", text: reviewStanding });
                        return;
                    }
                } catch {
                    if (isActive()) setMessage({ kind: "error", text: "경기 전 상태를 확인하지 못해 저장하지 않았습니다. 다시 시도하세요." });
                    return;
                }
                if (!result.payload) {
                    setMessage({ kind: "error", text: result.error ?? "입력을 확인하세요." });
                    return;
                }
                pending.current = prepareCreate(result.payload);
                setForm(form);
                setAttempt(pending.current);
            }
            const submitted = pending.current;
            const outcome = await writeGame({ kind: "create", attempt: submitted }, queries.invalidate);
            if (!isActive() || pending.current !== submitted) return;
            if (outcome.status !== "saved") {
                if (outcome.status !== "unconfirmed") {
                    pending.current = null;
                    setAttempt(null);
                }
                setMessage({ kind: "error", failure: outcome.failure });
                return;
            }
            pending.current = null;
            setAttempt(null);
            // 영수증 이후에는 생성 실패로 돌아가지 않는다. 제출 중에는 입력을 잠근다.
            const next = { ...emptyForm(), mode: formRef.current.mode };
            setForm(next);
            setBaseline(next);
            if (form.mode) setLastUsedModeId(form.mode.id);
            await refreshAfterWrite("save");
        } finally {
            submitting.current = false;
            if (isActive()) setSaving(false);
        }
    }

    async function handleUndo() {
        if (!isActive() || !ready || submitting.current || pending.current || !lastGame) return;
        confirmation.current = null;
        submitting.current = true;
        reading.current += 1;
        setSaving(true);
        setMessage(null);
        try {
            const state = await queries.record(localDateString(new Date()), "fresh");
            if (!isActive()) return;
            const game = state.last_game;
            if (!game) {
                applyRecord(state, form.mode, sameInput(form, baseline));
                setMessage({ kind: "error", text: "취소할 기록이 없습니다." });
                return;
            }
            const language = settingsRef.current.ui_language;
            const mode = modes.find(m => m.play_context_id === game.play_context_id);
            const detail = [
                translateMessage("마지막 기록을 취소할까요?", language),
                "",
                [formatPlayedAt(game.played_at, language), mode ? formatModeName(mode.display_name, language) : game.play_context_id].filter(Boolean).join(" · "),
                [game.my_deck, game.opp_deck].map(deck => formatDeckName(deck ?? "", language, decks)).join(" vs "),
                [turnOrderLabel(game.turn_order, language), resultLabel(game.result, language),
                    game.turns === null ? "" : translateMessage("{turns}턴", language, { turns: game.turns })].filter(Boolean).join(" · "),
            ].join("\n");
            if (!window.confirm(detail)) {
                if (isActive() && applyRecord(state, form.mode, sameInput(form, baseline))) {
                    setMessage({ kind: "error", text: reviewStanding });
                }
                return;
            }
            if (!isActive()) return;
            const applied = await undoLatestGame(game).finally(queries.invalidate);
            if (!isActive()) return;
            if (!applied) {
                const latest = await queries.record(localDateString(new Date()), "fresh");
                if (!isActive()) return;
                applyRecord(latest, form.mode, sameInput(form, baseline));
                setMessage({ kind: "error", text: "최근 기록이 변경되어 취소하지 않았습니다. 다시 확인하세요." });
                return;
            }
            await refreshAfterWrite("undo");
        } catch (error) {
            if (!isActive()) return;
            setReady(false);
            setMessage({ kind: "error", failure: classifyOperationError("undoGame", error) });
        } finally {
            submitting.current = false;
            if (isActive()) setSaving(false);
        }
    }

    const dirty = !sameInput(form, baseline);
    useEffect(() => {
        if (!dirty && !attempt) return;
        const handler = (event: BeforeUnloadEvent) => { event.preventDefault(); };
        window.addEventListener("beforeunload", handler);
        return () => window.removeEventListener("beforeunload", handler);
    }, [dirty, attempt]);

    function handleRefresh() {
        if (isActive()) open(true);
    }

    const localizedMessage = message ? {
        kind: message.kind,
        text: "failure" in message
            ? formatOperationError(message.failure, settings.ui_language)
            : translateMessage(message.text, settings.ui_language),
    } : null;

    return {
        modes, decks, record, lastGame, ready, attempt, form, setForm,
        saving, message: localizedMessage, loading, open, selectMode, handleSave, handleUndo, handleRefresh,
    };
}

function emptyForm(): GameFormState {
    return {
        mode: null, result: null, turnOrder: "first", myDeck: "", oppDeck: "", turns: 1,
        endReason: "regular", note: "", memoEnabled: true, scoreInputMode: "delta", editing: false,
        scoreBase: 0, scoreBeforeInput: "", scoreDelta: "", scoreAfter: "",
        ratingBase: null, ratingBeforeInput: "", ratingDelta: "", ratingAfter: "",
        rankBefore: null, rankAfter: null, playedAt: "", timezoneOffsetMinutes: null,
    };
}

function applyMode(
    current: GameFormState,
    mode: GameMode | null,
    record: RecordState,
    settings: { memo_enabled: boolean; score_input_mode: GameFormState["scoreInputMode"] },
    fullReset: boolean,
): GameFormState {
    const games = record.latest_by_mode;
    const lastMyDeck = record.last_my_deck ?? "";
    const base: GameFormState = {
        ...(fullReset ? emptyForm() : current), mode, memoEnabled: settings.memo_enabled, scoreInputMode: settings.score_input_mode,
        myDeck: fullReset ? lastMyDeck : current.myDeck,
        editing: false, scoreBase: 0, scoreBeforeInput: "", scoreDelta: "", scoreAfter: "",
        ratingBase: null, ratingBeforeInput: "", ratingDelta: "", ratingAfter: "", rankBefore: null, rankAfter: null,
    };
    if (mode === null) return base;
    const context = mode.play_context_id;
    if (mode.standing_kind === "event_points") {
        const last = games.find((game) => game.play_context_id === context
            && game.standing_kind === "event_points" && game.event_points_after !== null);
        base.scoreBase = last?.event_points_after ?? 0;
    } else if (mode.standing_kind === "rating") {
        const last = games.find((game) => game.play_context_id === context
            && game.standing_kind === "rating" && game.rating_after !== null);
        base.ratingBase = last?.rating_after ?? null;
    } else {
        const last = games.find((game) => game.play_context_id === context && game.standing_kind === "rank"
            && game.rank_tier_after !== null && game.rank_division_after !== null);
        const before = last
            ? { tier: last.rank_tier_after as string, division: last.rank_division_after as number }
            : { tier: RANK_TIERS[0], division: RANK_DIVISION_MIN };
        base.rankBefore = before;
        base.rankAfter = before;
    }
    return base;
}

function localNaiveIso(date: Date): string {
    const pad = (value: number) => String(value).padStart(2, "0");
    return `${localDateString(date)}T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
}

function localDateString(date: Date): string {
    const pad = (value: number) => String(value).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** 사용자 입력 필드가 기준(마지막 저장/리셋 상태)과 같은지 비교한다. */
function sameInput(a: GameFormState, b: GameFormState): boolean {
    return a.mode?.id === b.mode?.id && a.result === b.result && a.turnOrder === b.turnOrder
        && a.myDeck === b.myDeck && a.oppDeck === b.oppDeck && a.turns === b.turns
        && a.endReason === b.endReason && a.note === b.note
        && a.scoreBeforeInput === b.scoreBeforeInput && a.scoreDelta === b.scoreDelta && a.scoreAfter === b.scoreAfter
        && a.ratingBeforeInput === b.ratingBeforeInput && a.ratingDelta === b.ratingDelta && a.ratingAfter === b.ratingAfter
        && sameRank(a.rankBefore, b.rankBefore) && sameRank(a.rankAfter, b.rankAfter);
}

/** 모드 전환 시 사라지는 수동 입력이 있는지 확인한다. */
function hasTypedStanding(form: GameFormState, baseline: GameFormState): boolean {
    return form.scoreDelta !== "" || form.scoreAfter !== "" || form.ratingDelta !== ""
        || form.ratingAfter !== "" || form.ratingBeforeInput !== ""
        || !sameRank(form.rankBefore, baseline.rankBefore) || !sameRank(form.rankAfter, baseline.rankAfter);
}
