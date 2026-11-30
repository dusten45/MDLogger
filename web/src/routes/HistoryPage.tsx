// 기록 목록 화면 (spec §8.1). 전체/모드 필터, 수정·삭제(낙관적 동시성).

import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { GameDetailForm } from "../components/record/GameDetailForm";
import { fetchDecks } from "../decks/deckCatalog";
import {
    deleteGame,
    GameConflictError,
    getHistoryPage,
    type HistoryPageResult,
    updateGame,
} from "../games/gameApi";
import {
    buildGamePayload,
    findModeForGame,
    gameToFormState,
    syntheticModeForGame,
    type GameFormState,
} from "../games/formModel";
import {
    formatStandingChange,
    label,
    RESULT_LABELS,
    TURN_ORDER_LABELS,
} from "../games/labels";
import { listGameModes } from "../games/modes";
import type { Game, GameMode } from "../games/types";
import { resultLabel } from "../i18n/messages";
import { useI18n } from "../i18n/useI18n";
import { useSettings } from "../settings/useSettings";
import "./history.css";

interface Message {
    kind: "error" | "success";
    text: string;
}

export function HistoryPage() {
    const { isSessionCurrent } = useAuth();
    const { settings } = useSettings();
    const { language, t } = useI18n();
    const [modes, setModes] = useState<GameMode[]>([]);
    const [decks, setDecks] = useState<string[]>([]);
    const [games, setGames] = useState<Game[]>([]);
    const [filter, setFilter] = useState<string>("all");
    const [editingGame, setEditingGame] = useState<Game | null>(null);
    const [editForm, setEditForm] = useState<GameFormState | null>(null);
    const [message, setMessage] = useState<Message | null>(null);
    const [busy, setBusy] = useState(false);
    const [loading, setLoading] = useState(true);
    const [page, setPage] = useState<HistoryPageResult | null>(null);
    const [moreLoading, setMoreLoading] = useState(false);
    const [stale, setStale] = useState(false);
    const [reload, setReload] = useState(0);
    const generation = useRef(0);
    const active = useRef(true);
    const isActive = useCallback(() => active.current && isSessionCurrent(), [isSessionCurrent]);
    const contextId = modes.find((mode) => mode.id === filter)?.play_context_id ?? null;

    useEffect(() => {
        active.current = true;
        return () => { active.current = false; generation.current += 1; };
    }, []);

    const refresh = useCallback(async (messages: { success: Message | null; failure: Message } = {
        success: null,
        failure: { kind: "error", text: "기록 목록을 불러오지 못했습니다." },
    }) => {
        if (!isActive()) return;
        const ticket = ++generation.current;
        setLoading(true);
        setMoreLoading(false);
        try {
            const result = await getHistoryPage(contextId);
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
    }, [contextId, isActive]);

    useEffect(() => {
        if (!isActive()) return;
        let cancelled = false;
        const ticket = ++generation.current;
        Promise.all([
            listGameModes(),
            fetchDecks().catch(() => ["기타"]),
            getHistoryPage(contextId),
        ])
            .then(([modeRows, deckRows, result]) => {
                if (!isActive() || cancelled || ticket !== generation.current) {
                    return;
                }
                setModes(modeRows);
                setDecks(deckRows);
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
    }, [contextId, reload, isActive]);

    function selectFilter(value: string) {
        if (value === filter) return;
        generation.current += 1;
        setFilter(value);
        setGames([]);
        setPage(null);
        setLoading(true);
        setMoreLoading(false);
        setEditingGame(null);
        setEditForm(null);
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

    function startEdit(game: Game) {
        invalidateReads();
        const mode = findModeForGame(modes, game) ?? syntheticModeForGame(game);
        setEditingGame(game);
        setEditForm(gameToFormState(game, mode, settings));
        setMessage(null);
    }

    function cancelEdit() {
        invalidateReads();
        setEditingGame(null);
        setEditForm(null);
        setMessage(null);
    }

    async function saveEdit() {
        if (!isActive() || !editingGame || !editForm || busy) {
            return;
        }
        invalidateReads();
        const result = buildGamePayload({
            ...editForm,
            playedAt: editingGame.played_at,
            timezoneOffsetMinutes: editingGame.timezone_offset_minutes,
        });
        if (result.error || !result.payload) {
            setMessage({
                kind: "error",
                text: result.error ?? "입력을 확인하세요.",
            });
            return;
        }
        setBusy(true);
        setMessage(null);
        try {
            await updateGame(
                editingGame.id,
                editingGame.change_version,
                result.payload,
            );
            if (!isActive()) return;
            setEditingGame(null);
            setEditForm(null);
            await refreshAfterWrite("기록을 수정했습니다.");
        } catch (error) {
            if (!isActive()) return;
            setMessage({
                kind: "error",
                text:
                    error instanceof GameConflictError
                        ? "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 수정하세요."
                        : error instanceof Error
                            ? error.message
                            : "기록 수정에 실패했습니다.",
            });
            if (error instanceof GameConflictError) {
                setEditingGame(null);
                setEditForm(null);
            }
        } finally {
            if (isActive()) setBusy(false);
        }
    }

    async function handleDelete(game: Game) {
        if (!isActive() || busy) return;
        if (!window.confirm(t("이 기록을 삭제할까요?"))) {
            return;
        }
        invalidateReads();
        setBusy(true);
        setMessage(null);
        try {
            await deleteGame(game.id, game.change_version);
            if (!isActive()) return;
            setGames((previous) => previous.filter((row) => row.id !== game.id));
            await refreshAfterWrite("기록을 삭제했습니다.");
        } catch (error) {
            if (!isActive()) return;
            setMessage({
                kind: "error",
                text:
                    error instanceof GameConflictError
                        ? "다른 기기에서 수정된 기록입니다. 새로고침 후 다시 확인하세요."
                        : error instanceof Error
                            ? error.message
                            : "기록 삭제에 실패했습니다.",
            });
        } finally {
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
                        {t(mode.display_name)}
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
                    {t(message.text)}
                </p>
            ) : null}
            <button type="button" disabled={busy || moreLoading || loading} onClick={() => {
                if (modes.length === 0) { setLoading(true); setReload((value) => value + 1); return; }
                void refresh();
            }}>{t("새로고침")}</button>
            {loading ? <p role="status">{t("기록 목록을 불러오는 중...")}</p> : null}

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
                            mode: editingGame
                                ? t(
                                      modes.find(
                                          (mode) =>
                                              mode.play_context_id ===
                                              editingGame.play_context_id,
                                      )?.display_name ?? "기록",
                                  )
                                : "",
                        })}
                    </p>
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
                                    onClick={() =>
                                        setEditForm((current) =>
                                            current
                                                ? { ...current, result: value }
                                                : current,
                                        )
                                    }
                                >
                                    {resultLabel(value, language)}
                                </button>
                            ))}
                        </div>
                    </div>
                    <GameDetailForm
                        state={editForm}
                        decks={decks}
                        onChange={(patch) =>
                            setEditForm((current) =>
                                current ? { ...current, ...patch } : current,
                            )
                        }
                    />
                    <div className="record-actions">
                        <button
                            type="button"
                            className="primary-button"
                            onClick={saveEdit}
                            disabled={busy}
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
                                    game={game}
                                    modes={modes}
                                    onEdit={() => startEdit(game)}
                                    onDelete={() => handleDelete(game)}
                                    busy={busy || moreLoading || stale}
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
                                    game={game}
                                    modes={modes}
                                    onEdit={() => startEdit(game)}
                                    onDelete={() => handleDelete(game)}
                                    busy={busy || moreLoading || stale}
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

function GameRow({
    game,
    modes,
    onEdit,
    onDelete,
    busy,
}: {
    game: Game;
    modes: GameMode[];
    onEdit(): void;
    onDelete(): void;
    busy: boolean;
}) {
    const { formatDeck, language, t } = useI18n();
    const modeLabel = t(modeDisplayName(game, modes));
    const myDeck = game.my_deck ? formatDeck(game.my_deck) : "—";
    const oppDeck = game.opp_deck ? formatDeck(game.opp_deck) : "—";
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
                <span className="history-item__time">
                    {game.played_at.replace("T", " ")}
                </span>
            </div>
            <p className="history-item__decks">
                {myDeck} vs {oppDeck}
            </p>
            <p className="history-item__meta">
                {label(TURN_ORDER_LABELS, game.turn_order, "—", language)}
                {game.turns !== null
                    ? ` · ${t("{turns}턴", { turns: game.turns })}`
                    : ""}{" "}
                · {formatStandingChange(game, language)}
            </p>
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
        </div>
    );
}

function GameTableRow({
    game,
    modes,
    onEdit,
    onDelete,
    busy,
}: {
    game: Game;
    modes: GameMode[];
    onEdit(): void;
    onDelete(): void;
    busy: boolean;
}) {
    const { formatDeck, language, t } = useI18n();
    const myDeck = game.my_deck ? formatDeck(game.my_deck) : "—";
    const oppDeck = game.opp_deck ? formatDeck(game.opp_deck) : "—";
    return (
        <tr>
            <td className="history-table__time">
                {game.played_at.replace("T", " ")}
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
            <td>{t(modeDisplayName(game, modes))}</td>
            <td>
                {myDeck} vs {oppDeck}
            </td>
            <td>
                {label(TURN_ORDER_LABELS, game.turn_order, "—", language)}
                {game.turns !== null
                    ? ` · ${t("{turns}턴", { turns: game.turns })}`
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

function modeDisplayName(game: Game, modes: GameMode[]): string {
    return (
        modes.find((mode) => mode.play_context_id === game.play_context_id)
            ?.display_name ?? "기록"
    );
}

