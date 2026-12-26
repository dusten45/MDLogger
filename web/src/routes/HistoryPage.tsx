// 기록 목록 화면 (spec §8.1). 전체/모드 필터, 수정·삭제(낙관적 동시성).

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { GameDetailForm } from "../components/record/GameDetailForm";
import { getHistoryPage, type HistoryPageResult } from "../games/gameApi";
import type { HistoryChange } from "../games/gameWrites";
import {
    buildGamePayload,
    findModeForGame,
    syntheticModeForGame,
} from "../games/formModel";
import {
    formatStandingChange,
    label,
    RESULT_LABELS,
    TURN_ORDER_LABELS,
} from "../games/labels";
import { useSessionEditor, useSessionQueries } from "../games/recordContext";
import type { Game, GameMode } from "../games/types";
import { formatOperationError, type OperationError } from "../i18n/errors";
import { formatNumber, formatPlayedAt } from "../i18n/format";
import { endReasonLabel, resultLabel, translateMessage } from "../i18n/messages";
import { formatModeName } from "../i18n/modeNames";
import { useI18n } from "../i18n/useI18n";
import type { UiLanguage } from "../settings/webSettings";
import "./history.css";

type Message = { kind: "error" | "success"; text: string }
    | { kind: "error"; failure: OperationError };

export function HistoryPage() {
    const { isSessionCurrent } = useAuth();
    const queries = useSessionQueries();
    const editor = useSessionEditor();
    const { language, t } = useI18n();
    const [modes, setModes] = useState<GameMode[]>(() => queries.cachedModes(true) ?? []);
    const [decks, setDecks] = useState(() => queries.cachedDecks());
    const themes = useMemo(() => new Set(decks), [decks]);
    const [games, setGames] = useState<Game[]>([]);
    const [filter, setFilter] = useState<string>("all");
    const { game: editingGame, form: editForm } = editor;
    const latest = editingGame && editor.conflict
        ? latestForEdit(editingGame, editor.conflict.remote, games)
        : undefined;
    const [message, setMessage] = useState<Message | null>(null);
    const [writing, setBusy] = useState(false);
    const busy = writing || editor.saving;
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState<HistoryPageResult | null>(null);
    const [moreLoading, setMoreLoading] = useState(false);
    const [stale, setStale] = useState(false);
    const [reload, setReload] = useState(0);
    const generation = useRef(0);
    const submitting = useRef(false);
    const active = useRef(true);
    const isActive = useCallback(() => active.current && isSessionCurrent(), [isSessionCurrent]);
    const contextId = modes.find((mode) => mode.id === filter)?.play_context_id ?? null;

    useEffect(() => {
        active.current = true;
        return () => { active.current = false; generation.current += 1; };
    }, []);

    useEffect(() => queries.subscribe(() => {
        // A write from the previous route invalidates even a pending first page.
        // Our own writes refresh below, preserving their confirmation message.
        if (!isActive() || submitting.current) return;
        generation.current += 1;
        setStale(true);
        setLoading(true);
        setMoreLoading(false);
        setReload(value => value + 1);
    }), [isActive, queries]);

    const refresh = useCallback(async (messages: { success: Message | null; failure: Message } = {
        success: null,
        failure: { kind: "error", text: "기록 목록을 불러오지 못했습니다." },
    }) => {
        if (!isActive()) return;
        const ticket = ++generation.current;
        setLoading(true);
        setMoreLoading(false);
        try {
            const result = await queries.history(contextId, "fresh");
            if (!isActive() || ticket !== generation.current) return;
            setGames(result.games);
            setPage(result);
            setStale(false);
            setMessage(messages.success);
        } catch {
            if (isActive() && ticket === generation.current) setMessage(messages.failure);
        } finally {
            if (isActive() && ticket === generation.current) setLoading(false);
        }
    }, [contextId, isActive, queries]);

    useEffect(() => {
        if (!isActive()) return;
        let cancelled = false;
        const ticket = ++generation.current;
        void queries.decks.read().then(rows => {
            if (!cancelled && isActive()) setDecks(rows);
        });
        Promise.all([
            queries.modes(true),
            queries.history(contextId),
        ])
            .then(([modeRows, result]) => {
                if (!isActive() || cancelled || ticket !== generation.current) {
                    return;
                }
                setModes(modeRows);
                setMessage(null);
                setGames(result.games);
                setPage(result);
                setStale(false);
            })
            .catch(() => {
                if (isActive() && !cancelled && ticket === generation.current) {
                    setMessage({
                        kind: "error",
                        text: "기록 목록을 불러오지 못했습니다.",
                    });
                }
            })
            .finally(() => {
                if (isActive() && !cancelled && ticket === generation.current) {
                    setLoading(false);
                }
            });
        return () => {
            cancelled = true;
        };
    }, [contextId, reload, isActive, queries]);

    function selectFilter(value: string) {
        if (value === filter) return;
        generation.current += 1;
        setFilter(value);
        setGames([]);
        setPage(null);
        setLoading(true);
        setMoreLoading(false);
        setMessage(null);
    }

    async function loadMore() {
        if (!isActive() || !page?.has_more || !page.next_cursor || moreLoading) return;
        setMoreLoading(true);
        const ticket = ++generation.current;
        try {
            const result = await getHistoryPage(contextId, page.next_cursor, page.snapshot_version);
            if (!isActive() || ticket !== generation.current) return;
            if (result.stale) {
                setStale(true);
                await refresh({
                    success: { kind: "error", text: "다른 기기의 변경이 있어 첫 페이지부터 다시 불러왔습니다." },
                    failure: { kind: "error", text: "기록이 변경되었습니다. 최신 목록을 불러오지 못했으니 새로고침하세요." },
                });
            } else {
                setGames((previous) => [...previous, ...result.games]);
                setPage(result);
            }
        } catch {
            if (isActive() && ticket === generation.current) setMessage({ kind: "error", text: "다음 기록을 불러오지 못했습니다. 다시 시도하세요." });
        } finally {
            if (isActive() && ticket === generation.current) setMoreLoading(false);
        }
    }

    async function refreshAfterWrite(success: string) {
        setStale(true);
        setMessage({ kind: "success", text: success });
        await refresh({
            success: { kind: "success", text: success },
            failure: { kind: "success", text: `${success} 목록 갱신에 실패했습니다. 새로고침하세요.` },
        });
    }

    function invalidateReads() {
        // 쓰기·편집 피드백도 같은 세대를 소유한다. 옛 읽기의 finally도 반영하지 않는다.
        generation.current += 1;
        setLoading(false);
        setMoreLoading(false);
    }

    function startEdit(game: Game, keepChanges = false) {
        if (busy || !isActive()) return;
        if (!keepChanges && editor.dirty && !window.confirm(t("저장하지 않은 수정 내용을 버릴까요?"))) return;
        invalidateReads();
        const mode = findModeForGame(modes, game) ?? syntheticModeForGame(game);
        editor.start(game, mode, keepChanges);
        setMessage(keepChanges ? { kind: "success", text: "최신 기록에 수정 내용을 옮겼습니다. 확인 후 저장하세요." } : null);
    }

    function cancelEdit() {
        if (busy || (editor.dirty && !window.confirm(t("저장하지 않은 수정 내용을 버릴까요?")))) return;
        invalidateReads();
        editor.cancel();
        setMessage(null);
    }

    async function saveEdit() {
        if (!isActive() || !editingGame || !editForm || editor.conflict || busy || submitting.current) {
            return;
        }
        invalidateReads();
        const result = buildGamePayload({
            ...editForm,
            playedAt: editingGame.played_at,
            timezoneOffsetMinutes: editingGame.timezone_offset_minutes,
        }, decks);
        if (result.error || !result.payload) {
            setMessage({
                kind: "error",
                text: result.error ?? "입력을 확인하세요.",
            });
            return;
        }
        await submitChange({ kind: "update", game: editingGame, payload: result.payload });
    }

    async function handleDelete(game: Game) {
        if (!isActive() || busy || submitting.current || editingGame?.id === game.id) return;
        if (!window.confirm(t("이 기록을 삭제할까요?"))) {
            return;
        }
        invalidateReads();
        await submitChange({ kind: "delete", game });
    }

    async function submitChange(change: HistoryChange) {
        const ticket = generation.current;
        submitting.current = true;
        setBusy(true);
        setMessage(null);
        try {
            const outcome = await editor.submit(change);
            if (!outcome || !isActive() || ticket !== generation.current) return;
            if (outcome.status === "conflict") {
                setStale(true);
                await refresh({
                    success: change.kind === "delete" ? { kind: "error", failure: outcome.failure } : null,
                    failure: { kind: "error", text: "기록이 변경되었습니다. 최신 목록을 불러오지 못했으니 새로고침하세요." },
                });
                return;
            }
            if (outcome.status !== "saved") {
                if (change.kind === "delete") setMessage({ kind: "error", failure: outcome.failure });
                return;
            }
            if (change.kind === "delete") {
                setGames((previous) => previous.filter((row) => row.id !== change.game.id));
            }
            await refreshAfterWrite(change.kind === "delete" ? "기록을 삭제했습니다." : "기록을 수정했습니다.");
        } finally {
            submitting.current = false;
            if (isActive()) setBusy(false);
        }
    }

    if (loading && modes.length === 0) {
        return <p className="auth-loading">{t("기록 목록을 불러오는 중...")}</p>;
    }

    return (
        <section aria-labelledby="history-title" className="history-page">
            <h1 id="history-title" className="page-title">
                {t("기록 목록")}
            </h1>

            <div
                className="segmented history-filter"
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
                    disabled={busy || moreLoading}
                    onClick={() => selectFilter("all")}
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
                        disabled={busy || moreLoading}
                        onClick={() => selectFilter(mode.id)}
                    >
                        {formatModeName(mode.display_name, language)}
                    </button>
                ))}
            </div>

            {message ? (
                <p
                    className={
                        message.kind === "error"
                            ? "form-message form-message--error"
                            : "form-message form-message--success"
                    }
                    role="status"
                >
                    {"failure" in message ? formatOperationError(message.failure, language) : t(message.text)}
                </p>
            ) : null}
            <button type="button" disabled={busy || moreLoading || loading} onClick={() => {
                if (modes.length === 0) { setLoading(true); setReload((value) => value + 1); return; }
                void refresh();
            }}>{t("새로고침")}</button>
            {loading ? <p role="status">{t("기록 목록을 불러오는 중...")}</p> : null}

            {editor.failure ? (
                <p className="form-message form-message--error" role="status">
                    {formatOperationError(editor.failure, language)}
                </p>
            ) : null}
            {editingGame && editForm ? (
                <section
                    className="section-surface"
                    aria-labelledby="edit-title"
                >
                    <h2 id="edit-title" className="section-surface__title">
                        {t("기록 수정")}
                    </h2>
                    <p className="history-item__meta">
                        {t("모드: {mode}", {
                            mode: modeDisplayName(editingGame, modes, language),
                        })}
                    </p>
                    {editor.conflict ? (
                        <div className="history-item history-conflict">
                            <p role="status" className="form-message form-message--error">
                                {latest
                                    ? t("다른 기기에서 변경한 기록입니다. 아래 최신 기록과 작성 중인 내용을 비교하세요.")
                                    : t("수정 내용을 유지했습니다. 새로고침 후 최신 기록을 확인하세요. 삭제된 기록은 수정할 수 없습니다.")}
                            </p>
                            {latest ? <>
                                <GameRow game={latest} modes={modes} themes={themes} />
                                <button type="button" disabled={busy || loading} onClick={() => startEdit(latest, true)}>
                                    {t("내가 수정한 항목만 최신 기록에 옮기기")}
                                </button>
                            </> : null}
                        </div>
                    ) : null}
                    <fieldset disabled={busy} className="history-edit-fields">
                        <div className="field">
                            <span className="field__label">{t("결과")}</span>
                            <div
                                className="segmented"
                                role="group"
                                aria-label={t("결과")}
                            >
                                {(["win", "lose"] as const).map((value) => (
                                    <button
                                        key={value}
                                        type="button"
                                        className={
                                            editForm.result === value
                                                ? "segmented__button segmented__button--active"
                                                : "segmented__button"
                                        }
                                        aria-pressed={editForm.result === value}
                                        onClick={() => editor.patch({ result: value })}
                                    >
                                        {resultLabel(value, language)}
                                    </button>
                                ))}
                            </div>
                        </div>
                        <GameDetailForm
                            state={editForm}
                            decks={decks}
                            onChange={editor.patch}
                        />
                    </fieldset>
                    <div className="record-actions">
                        <button
                            type="button"
                            className="primary-button"
                            onClick={saveEdit}
                            disabled={busy || !!editor.conflict}
                        >
                            {busy ? t("저장 중...") : t("수정 저장")}
                        </button>
                        <button
                            type="button"
                            onClick={cancelEdit}
                            disabled={busy}
                        >
                            {t("취소")}
                        </button>
                    </div>
                </section>
            ) : null}

            {games.length === 0 ? (page ? (
                <p className="page-description">{t("기록이 없습니다.")}</p>
            ) : null) : (
                <>
                    <ul className="history-list">
                        {games.map((game) => (
                            <li key={game.id} className="history-item">
                                <GameRow
                                    themes={themes}
                                    game={game}
                                    modes={modes}
                                    onEdit={() => startEdit(game)}
                                    onDelete={() => handleDelete(game)}
                                    busy={busy || moreLoading || stale || editingGame?.id === game.id}
                                />
                            </li>
                        ))}
                    </ul>
                    <table className="history-table">
                        <thead>
                            <tr>
                                <th scope="col">{t("시각")}</th>
                                <th scope="col">{t("결과")}</th>
                                <th scope="col">{t("모드")}</th>
                                <th scope="col">{t("덱")}</th>
                                <th scope="col">{t("진행")}</th>
                                <th scope="col">{t("상태 변화")}</th>
                                <th scope="col">{t("작업")}</th>
                            </tr>
                        </thead>
                        <tbody>
                            {games.map((game) => (
                                <GameTableRow
                                    key={game.id}
                                    themes={themes}
                                    game={game}
                                    modes={modes}
                                    onEdit={() => startEdit(game)}
                                    onDelete={() => handleDelete(game)}
                                    busy={busy || moreLoading || stale || editingGame?.id === game.id}
                                />
                            ))}
                        </tbody>
                    </table>
                </>
            )}
            {page?.has_more ? <button type="button" disabled={busy || moreLoading || loading || stale} onClick={loadMore}>
                {moreLoading ? t("불러오는 중...") : t("더 보기")}
            </button> : null}
        </section>
    );
}

function latestForEdit(original: Game, remote: Game | null, games: Game[]) {
    const listed = games.find(row => row.id === original.id);
    const latest = remote?.id === original.id && (!listed || remote.change_version >= listed.change_version)
        ? remote : listed;
    return latest && !latest.deleted_at && Number.isSafeInteger(latest.change_version)
        && latest.change_version > original.change_version
        && latest.play_context_id === original.play_context_id && latest.standing_kind === original.standing_kind
        ? latest : undefined;
}

function GameRow({
    game,
    themes,
    modes,
    onEdit,
    onDelete,
    busy,
}: {
    game: Game;
    themes: ReadonlySet<string>;
    modes: GameMode[];
    onEdit?(): void;
    onDelete?(): void;
    busy?: boolean;
}) {
    const { formatDeck, language, t } = useI18n();
    const modeLabel = modeDisplayName(game, modes, language);
    const myDeck = game.my_deck ? formatDeck(game.my_deck, themes) : "—";
    const oppDeck = game.opp_deck ? formatDeck(game.opp_deck, themes) : "—";
    return (
        <div className="history-item__body">
            <div className="history-item__head">
                <span
                    className={
                        game.result === "win"
                            ? "result-badge result-badge--win"
                            : "result-badge result-badge--lose"
                    }
                >
                    {label(RESULT_LABELS, game.result, "—", language)}
                </span>
                <span className="mode-badge">{modeLabel}</span>
                <time className="history-item__time" dateTime={game.played_at}>
                    {formatPlayedAt(game.played_at, language, "full")}
                </time>
            </div>
            <p className="history-item__decks">
                {t("{myDeck} 대 {oppDeck}", { myDeck, oppDeck })}
            </p>
            <p className="history-item__meta">
                {label(TURN_ORDER_LABELS, game.turn_order, "—", language)}
                {game.turns !== null
                    ? ` · ${t("{turns}턴", { turns: formatNumber(game.turns, language) })}`
                    : ""}{" "}
                · {formatStandingChange(game, language)}
            </p>
            {onEdit && onDelete ? (
                <div className="history-item__actions">
                    <button type="button" onClick={onEdit} disabled={busy}>
                        {t("수정")}
                    </button>
                    <button
                        type="button"
                        className="danger"
                        onClick={onDelete}
                        disabled={busy}
                    >
                        {t("삭제")}
                    </button>
                </div>
            ) : <>
                <p className="history-item__meta">{game.end_reason && endReasonLabel(game.end_reason, language)}</p>
                <p className="history-conflict__note">{game.note || "—"}</p>
            </>}
        </div>
    );
}

function GameTableRow({
    game,
    themes,
    modes,
    onEdit,
    onDelete,
    busy,
}: {
    game: Game;
    themes: ReadonlySet<string>;
    modes: GameMode[];
    onEdit(): void;
    onDelete(): void;
    busy: boolean;
}) {
    const { formatDeck, language, t } = useI18n();
    const myDeck = game.my_deck ? formatDeck(game.my_deck, themes) : "—";
    const oppDeck = game.opp_deck ? formatDeck(game.opp_deck, themes) : "—";
    return (
        <tr>
            <td className="history-table__time">
                <time dateTime={game.played_at}>{formatPlayedAt(game.played_at, language, "full")}</time>
            </td>
            <td>
                <span
                    className={
                        game.result === "win"
                            ? "result-badge result-badge--win"
                            : "result-badge result-badge--lose"
                    }
                >
                    {label(RESULT_LABELS, game.result, "—", language)}
                </span>
            </td>
            <td>{modeDisplayName(game, modes, language)}</td>
            <td>
                {t("{myDeck} 대 {oppDeck}", { myDeck, oppDeck })}
            </td>
            <td>
                {label(TURN_ORDER_LABELS, game.turn_order, "—", language)}
                {game.turns !== null
                    ? ` · ${t("{turns}턴", { turns: formatNumber(game.turns, language) })}`
                    : ""}
            </td>
            <td>{formatStandingChange(game, language)}</td>
            <td className="history-table__actions">
                <button type="button" onClick={onEdit} disabled={busy}>
                    {t("수정")}
                </button>
                <button
                    type="button"
                    className="danger"
                    onClick={onDelete}
                    disabled={busy}
                >
                    {t("삭제")}
                </button>
            </td>
        </tr>
    );
}

function modeDisplayName(game: Game, modes: GameMode[], language: UiLanguage): string {
    const name = modes.find((mode) => mode.play_context_id === game.play_context_id)?.display_name;
    return name === undefined ? translateMessage("기록", language) : formatModeName(name, language);
}
