// 기록 화면 (기본 화면, spec §5.2, §7). 핵심 기록 흐름:
// 모드 선택 → 승/패 → 상세 입력 → 저장(낙관적 동시성) → 마지막 기록 취소.

import { useLayoutEffect, useState } from "react";
import { GameDetailForm } from "../components/record/GameDetailForm";
import { useRecord, useSessionQueries } from "../games/recordContext";
import { formatNumber } from "../i18n/format";
import { resultLabel } from "../i18n/messages";
import { formatModeName } from "../i18n/modeNames";
import { useI18n } from "../i18n/useI18n";

export function RecordPage() {
    const {
        modes, decks, record, lastGame, ready, attempt, form, setForm,
        saving, message, loading, open, selectMode, handleSave, handleUndo, handleRefresh,
    } = useRecord();
    const { language, t } = useI18n();
    const queries = useSessionQueries();

    // Don't build the previous form just to remove it when the visit starts.
    // A pending draft stays available on the first visible frame.
    const [opening, setOpening] = useState(true);
    useLayoutEffect(() => {
        open();
        setOpening(false);
        // A history change may finish here. open() preserves an active draft.
        return queries.subscribe(open);
    }, [open, queries]);

    if (opening || loading) {
        return <p className="auth-loading">{t("기록 화면을 불러오는 중...")}</p>;
    }

    return (
        <section aria-labelledby="record-title" className="record-page">
            <h1 id="record-title" className="page-title">
                {t("기록")}
            </h1>
            <p className="record-today">
                {record
                    ? t("오늘 전적 {wins}승 {losses}패", {
                          wins: formatNumber(record.today.wins, language),
                          losses: formatNumber(record.today.losses, language),
                      })
                    : t("오늘 전적을 확인하지 못했습니다.")}
            </p>

            <div className="mode-chips" role="group" aria-label={t("경기 모드")}>
                {modes.map((mode) => (
                    <button
                        key={mode.id}
                        type="button"
                        className={form.mode?.id === mode.id ? "mode-chip mode-chip--active" : "mode-chip"}
                        aria-pressed={form.mode?.id === mode.id}
                        disabled={saving || !!attempt || !ready}
                        onClick={() => selectMode(mode.id)}
                    >
                        {formatModeName(mode.display_name, language)}
                    </button>
                ))}
            </div>

            <p className="result-prompt">{t("이번 듀얼의 결과를 기록하세요")}</p>
            <div className="result-buttons" role="group" aria-label={t("승/패")}>
                <button
                    type="button"
                    className={resultButtonClass("win", form.result)}
                    aria-pressed={form.result === "win"}
                    disabled={saving || !!attempt || !ready}
                    onClick={() => setForm((current) => ({ ...current, result: "win" }))}
                >
                    {resultLabel("win", language)}
                </button>
                <button
                    type="button"
                    className={resultButtonClass("lose", form.result)}
                    aria-pressed={form.result === "lose"}
                    disabled={saving || !!attempt || !ready}
                    onClick={() => setForm((current) => ({ ...current, result: "lose" }))}
                >
                    {resultLabel("lose", language)}
                </button>
            </div>

            {message ? (
                <p
                    className={message.kind === "error" ? "form-message form-message--error" : "form-message form-message--success"}
                    role="status"
                >
                    {message.text}
                </p>
            ) : null}

            <fieldset disabled={saving || !!attempt || !ready} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
                <GameDetailForm
                    state={form}
                    decks={decks}
                    onChange={(patch) => setForm((current) => ({ ...current, ...patch }))}
                />
            </fieldset>

            <div className="record-actions">
                <button
                    type="button"
                    className="primary-button"
                    onClick={handleSave}
                    disabled={saving || (!ready && !attempt)}
                >
                    {saving
                        ? t("저장 중...")
                        : attempt
                          ? t("같은 요청 다시 확인")
                          : t("저장")}
                </button>
                <button
                    type="button"
                    className="undo-button"
                    onClick={handleUndo}
                    disabled={saving || !!attempt || !ready || !lastGame}
                >
                    {t("마지막 기록 취소")}
                </button>
                <button type="button" disabled={saving || !!attempt} onClick={handleRefresh}>
                    {t("새로고침")}
                </button>
            </div>
        </section>
    );
}

function resultButtonClass(value: "win" | "lose", selected: "win" | "lose" | null): string {
    if (selected === null) {
        return value === "win" ? "result-button result-button--win" : "result-button result-button--lose";
    }
    if (selected === "win") {
        return value === "win" ? "result-button result-button--selected-win" : "result-button result-button--lose";
    }
    return value === "lose" ? "result-button result-button--selected-lose" : "result-button result-button--win";
}
