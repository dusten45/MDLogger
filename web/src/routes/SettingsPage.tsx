import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
    deleteAccount,
    downloadAccountExport,
    exportAccountData,
    revokeAllSessions,
} from "../auth/account";
import { useAuth } from "../auth/useAuth";
import { GitHubLink } from "../components/GitHubLink";
import { UnofficialNotice } from "../components/UnofficialNotice";
import { useSessionQueries } from "../games/recordContext";
import { resolvePreferredModeId } from "../games/modeSelection";
import type { GameMode } from "../games/types";
import { classifyOperationError, formatOperationError, type OperationError } from "../i18n/errors";
import { formatNumber } from "../i18n/format";
import { formatModeName } from "../i18n/modeNames";
import { useI18n } from "../i18n/useI18n";
import { CLIENT_VERSION } from "../lib/build";
import { useInstallPrompt } from "../lib/useInstallPrompt";
import {
    downloadPreferences,
    uploadPreferences,
} from "../settings/settingsSync";
import { useSettings } from "../settings/useSettings";
import {
    DEFAULT_MODE_LAST_USED,
    UI_LANGUAGE_OPTIONS,
} from "../settings/webSettings";
import { ACCENT_IDS, ACCENT_PRESETS } from "../theme/accentPresets";
import { resolveThemeMode } from "../theme/applyTheme";
import "./settings.css";

const THEME_OPTIONS = [
    { value: "system", label: "시스템" },
    { value: "light", label: "밝음" },
    { value: "dark", label: "어두움" },
] as const;

const ACCENT_LABELS: Readonly<Record<string, string>> = {
    blue: "파랑",
    indigo: "인디고",
    teal: "청록",
    magenta: "마젠타",
    amber: "호박",
};

const FONT_SCALE_OPTIONS = [0.8, 0.9, 1.0, 1.1, 1.25, 1.5];

const SCORE_INPUT_OPTIONS = [
    { value: "delta", label: "변동폭 입력" },
    { value: "direct", label: "직접 입력" },
] as const;

type Message =
    | { kind: "error" | "success"; text: string }
    | { kind: "error"; failure: OperationError };

export function SettingsPage() {
    const { user, signOut, isSessionCurrent } = useAuth();
    const { settings, updateSettings, resetSettings } = useSettings();
    const queries = useSessionQueries();
    const { language, setLanguage, t } = useI18n();
    const { canInstall, isStandalone, isIOS, promptInstall } =
        useInstallPrompt();
    const [modes, setModes] = useState<GameMode[]>(() => queries.cachedModes() ?? []);
    const selectedMode = resolvePreferredModeId(settings.default_mode, modes) ?? settings.default_mode;
    const [busy, setBusy] = useState<string | null>(null);
    const [message, setMessage] = useState<Message | null>(null);

    async function handleInstall() {
        const accepted = await promptInstall();
        if (accepted) {
            setMessage({
                kind: "success",
                text: "앱 설치 요청이 완료되었습니다.",
            });
        }
    }

    useEffect(() => {
        if (modes.length) return;
        let cancelled = false;
        queries.modes()
            .then((rows) => {
                if (!cancelled && isSessionCurrent()) {
                    setModes(rows);
                }
            })
            .catch(() => {
                if (!cancelled && isSessionCurrent()) {
                    setMessage({
                        kind: "error",
                        text: "모드 목록을 불러오지 못했습니다.",
                    });
                }
            });
        return () => {
            cancelled = true;
        };
    }, [queries, isSessionCurrent, modes.length]);

    async function handleExport() {
        setBusy("export");
        setMessage(null);
        try {
            const data = await exportAccountData();
            if (!isSessionCurrent()) return;
            if (data.user_id !== user?.id) throw new Error("Account mismatch.");
            downloadAccountExport(data);
            setMessage({
                kind: "success",
                text: "계정 데이터를 내보냈습니다.",
            });
        } catch (error) {
            setMessage({
                kind: "error",
                failure: classifyOperationError("exportAccount", error),
            });
        } finally {
            setBusy(null);
        }
    }

    async function handleRevokeAll() {
        setBusy("revoke");
        setMessage(null);
        try {
            await revokeAllSessions();
            if (!isSessionCurrent()) return;
            await signOut();
        } catch (error) {
            setMessage({
                kind: "error",
                failure: classifyOperationError("revokeSessions", error),
            });
            setBusy(null);
        }
    }

    async function handleSignOut() {
        setBusy("signOut");
        setMessage(null);
        try {
            const { error } = await signOut();
            if (error) {
                throw error;
            }
        } catch (error) {
            setMessage({ kind: "error", failure: classifyOperationError("signOut", error) });
        } finally {
            setBusy(null);
        }
    }

    async function handleDelete() {
        if (
            !window.confirm(
                t(
                    "계정과 서버에 저장된 개인 경기 기록을 삭제합니다. 이 작업은 되돌릴 수 없습니다. 계속할까요?",
                ),
            )
        ) {
            return;
        }
        setBusy("delete");
        setMessage(null);
        try {
            await deleteAccount();
            if (!isSessionCurrent()) return;
            await signOut();
        } catch (error) {
            setMessage({ kind: "error", failure: classifyOperationError("deleteAccount", error) });
            setBusy(null);
        }
    }

    async function handleUpload() {
        setBusy("upload");
        setMessage(null);
        try {
            await uploadPreferences(settings);
            setMessage({
                kind: "success",
                text: "설정을 서버에 업로드했습니다.",
            });
        } catch (error) {
            setMessage({ kind: "error", failure: classifyOperationError("uploadSettings", error) });
        } finally {
            setBusy(null);
        }
    }

    async function handleDownload() {
        setBusy("download");
        setMessage(null);
        try {
            const patch = await downloadPreferences();
            if (!isSessionCurrent()) return;
            if (patch === null) {
                setMessage({
                    kind: "success",
                    text: "서버에 저장된 설정이 없습니다.",
                });
            } else {
                updateSettings(patch);
                setMessage({
                    kind: "success",
                    text: "서버 설정을 불러왔습니다.",
                });
            }
        } catch (error) {
            setMessage({
                kind: "error",
                failure: classifyOperationError("downloadSettings", error),
            });
        } finally {
            setBusy(null);
        }
    }

    function handleReset() {
        if (
            !window.confirm(
                t("앱 설정을 기본값으로 되돌릴까요? 기록과 계정은 유지됩니다."),
            )
        ) {
            return;
        }
        resetSettings();
        setMessage({ kind: "success", text: "설정을 초기화했습니다." });
    }

    return (
        <section aria-labelledby="settings-title" className="settings-page">
            <h1 id="settings-title" className="page-title">
                {t("설정")}
            </h1>

            {message ? (
                <p
                    className={
                        message.kind === "error"
                            ? "form-message form-message--error"
                            : "form-message form-message--success"
                    }
                    role="status"
                >
                    {"failure" in message
                        ? formatOperationError(message.failure, language)
                        : t(message.text)}
                </p>
            ) : null}

            <section
                className="section-surface"
                aria-labelledby="appearance-title"
            >
                <h2 id="appearance-title" className="section-surface__title">
                    {t("화면 및 접근성")}
                </h2>

                <div className="field">
                    <span className="field__label">{t("테마")}</span>
                    <div
                        className="segmented"
                        role="group"
                        aria-label={t("테마")}
                    >
                        {THEME_OPTIONS.map((option) => (
                            <button
                                key={option.value}
                                type="button"
                                className={
                                    settings.theme_mode === option.value
                                        ? "segmented__button segmented__button--active"
                                        : "segmented__button"
                                }
                                aria-pressed={
                                    settings.theme_mode === option.value
                                }
                                onClick={() =>
                                    updateSettings({ theme_mode: option.value })
                                }
                            >
                                {t(option.label)}
                            </button>
                        ))}
                    </div>
                </div>

                <div className="field">
                    <span className="field__label">{t("강조색")}</span>
                    <div
                        className="accent-options"
                        role="group"
                        aria-label={t("강조색")}
                    >
                        {ACCENT_IDS.map((id) => {
                            const dark =
                                resolveThemeMode(settings.theme_mode) ===
                                "dark";
                            const swatch = dark
                                ? ACCENT_PRESETS[id].dark
                                : ACCENT_PRESETS[id].light;
                            const accentLabel = t(ACCENT_LABELS[id] ?? id);
                            return (
                                <button
                                    key={id}
                                    type="button"
                                    className={
                                        settings.accent_color === id
                                            ? "accent-swatch accent-swatch--active"
                                            : "accent-swatch"
                                    }
                                    aria-pressed={settings.accent_color === id}
                                    aria-label={accentLabel}
                                    onClick={() =>
                                        updateSettings({ accent_color: id })
                                    }
                                >
                                    <span
                                        className="accent-swatch__dot"
                                        style={{ background: swatch }}
                                    />
                                    {accentLabel}
                                </button>
                            );
                        })}
                    </div>
                </div>

                <div className="field">
                    <label className="field__label" htmlFor="font-scale">
                        {t("글자 크기")}
                    </label>
                    <select
                        id="font-scale"
                        value={settings.font_scale}
                        onChange={(event) =>
                            updateSettings({
                                font_scale: Number(event.target.value),
                            })
                        }
                    >
                        {FONT_SCALE_OPTIONS.map((scale) => (
                            <option key={scale} value={scale}>
                                {formatNumber(scale, language, { style: "percent" })}
                            </option>
                        ))}
                    </select>
                </div>

                <div className="field">
                    <span className="field__label">{t("언어")}</span>
                    <div
                        className="segmented"
                        role="group"
                        aria-label={t("언어")}
                    >
                        {UI_LANGUAGE_OPTIONS.map((option) => (
                            <button
                                key={option.value}
                                type="button"
                                lang={option.value}
                                className={
                                    language === option.value
                                        ? "segmented__button segmented__button--active"
                                        : "segmented__button"
                                }
                                aria-pressed={language === option.value}
                                onClick={() => setLanguage(option.value)}
                            >
                                {option.label}
                            </button>
                        ))}
                    </div>
                </div>
            </section>

            <section className="section-surface" aria-labelledby="pwa-title">
                <h2 id="pwa-title" className="section-surface__title">
                    {t("앱 설치")}
                </h2>
                {isStandalone ? (
                    <div className="pwa-status">
                        <p className="pwa-status__badge">
                            {t("✓ 앱이 설치되어 독립 실행 모드로 동작 중입니다")}
                        </p>
                        <p className="page-description">
                            {t(
                                "브라우저 주소창 없이 네이티브 앱 환경으로 실행 중입니다.",
                            )}
                        </p>
                    </div>
                ) : canInstall ? (
                    <div className="pwa-install">
                        <p className="page-description">
                            {t(
                                "MDLogger를 홈 화면에 설치하여 브라우저 주소창 없이 빠르고 편리하게 사용할 수 있습니다.",
                            )}
                        </p>
                        <button
                            type="button"
                            className="primary-button"
                            onClick={handleInstall}
                        >
                            {t("앱 설치하기")}
                        </button>
                    </div>
                ) : isIOS ? (
                    <div className="pwa-guide">
                        <p className="page-description">
                            {t("iPhone 또는 iPad에서 Safari의 공유 버튼을 누른 다음 ‘홈 화면에 추가’를 선택하세요.")}
                        </p>
                    </div>
                ) : (
                    <div className="pwa-guide">
                        <p className="page-description">
                            {t("브라우저 메뉴에서 ‘앱 설치’ 또는 ‘홈 화면에 추가’를 선택해 MDLogger를 설치하세요.")}
                        </p>
                    </div>
                )}
            </section>

            <section
                className="section-surface"
                aria-labelledby="recording-title"
            >
                <h2 id="recording-title" className="section-surface__title">
                    {t("기록")}
                </h2>
                <ToggleRow
                    label={t("메모 사용")}
                    description={t(
                        "끄면 새 경기의 메모 입력란을 숨깁니다. 기존 메모는 기록 수정 화면에서 확인할 수 있습니다.",
                    )}
                    checked={settings.memo_enabled}
                    onChange={(value) =>
                        updateSettings({ memo_enabled: value })
                    }
                />

                <div className="field">
                    <label className="field__label" htmlFor="default-mode">
                        {t("기본 모드")}
                    </label>
                    <select
                        id="default-mode"
                        value={selectedMode}
                        onChange={(event) =>
                            updateSettings({ default_mode: event.target.value })
                        }
                    >
                        <option value={DEFAULT_MODE_LAST_USED}>
                            {t("이전 모드 기억")}
                        </option>
                        {modes.map((mode) => (
                            <option key={mode.id} value={mode.id}>
                                {formatModeName(mode.display_name, language)}
                            </option>
                        ))}
                        {selectedMode !== DEFAULT_MODE_LAST_USED &&
                        !modes.some(
                            (mode) => mode.id === selectedMode,
                        ) ? (
                            <option value={selectedMode}>
                                {t("현재 목록에 없는 모드")}
                            </option>
                        ) : null}
                    </select>
                </div>

                <div className="field">
                    <span className="field__label">
                        {t("점수/레이팅 입력 방식")}
                    </span>
                    <div
                        className="segmented"
                        role="group"
                        aria-label={t("점수/레이팅 입력 방식")}
                    >
                        {SCORE_INPUT_OPTIONS.map((option) => (
                            <button
                                key={option.value}
                                type="button"
                                className={
                                    settings.score_input_mode === option.value
                                        ? "segmented__button segmented__button--active"
                                        : "segmented__button"
                                }
                                aria-pressed={
                                    settings.score_input_mode === option.value
                                }
                                onClick={() =>
                                    updateSettings({
                                        score_input_mode: option.value,
                                    })
                                }
                            >
                                {t(option.label)}
                            </button>
                        ))}
                    </div>
                </div>
            </section>

            <section className="section-surface" aria-labelledby="sync-title">
                <h2 id="sync-title" className="section-surface__title">
                    {t("설정 동기화")}
                </h2>
                <p className="page-description">
                    {t(
                        "취향 설정(테마·강조색·메모·기본 모드·입력 방식)만 수동으로 업로드하거나 다운로드할 수 있습니다. 언어와 글자 크기는 이 브라우저에만 저장됩니다.",
                    )}
                </p>
                <div className="settings-actions">
                    <button
                        type="button"
                        onClick={handleUpload}
                        disabled={busy !== null}
                    >
                        {busy === "upload"
                            ? t("업로드 중...")
                            : t("서버에 업로드")}
                    </button>
                    <button
                        type="button"
                        onClick={handleDownload}
                        disabled={busy !== null}
                    >
                        {busy === "download"
                            ? t("다운로드 중...")
                            : t("서버에서 다운로드")}
                    </button>
                </div>
            </section>

            <section
                className="section-surface"
                aria-labelledby="account-title"
            >
                <h2 id="account-title" className="section-surface__title">
                    {t("계정 및 데이터")}
                </h2>
                {user?.email ? (
                    <p className="account-email">{user.email}</p>
                ) : null}
                <p className="page-description">
                    {t(
                        "계정을 삭제하면 서버에 저장된 개인 경기 기록도 삭제됩니다. 듀얼 환경 분석용으로 이미 보관된 관측 데이터는 삭제되지 않습니다.",
                    )}
                </p>
                <div className="settings-actions">
                    <button
                        type="button"
                        onClick={handleExport}
                        disabled={busy !== null}
                    >
                        {busy === "export"
                            ? t("내보내는 중...")
                            : t("계정 데이터 내보내기")}
                    </button>
                    <button
                        type="button"
                        onClick={handleRevokeAll}
                        disabled={busy !== null}
                    >
                        {busy === "revoke"
                            ? t("처리 중...")
                            : t("모든 기기 로그아웃")}
                    </button>
                    <button type="button" onClick={handleSignOut} disabled={busy !== null}>
                        {busy === "signOut" ? t("처리 중...") : t("로그아웃")}
                    </button>
                    <button
                        type="button"
                        className="danger"
                        onClick={handleDelete}
                        disabled={busy !== null}
                    >
                        {busy === "delete" ? t("삭제 중...") : t("계정 삭제")}
                    </button>
                </div>
            </section>

            <section className="section-surface" aria-labelledby="reset-title">
                <h2 id="reset-title" className="section-surface__title">
                    {t("설정 초기화")}
                </h2>
                <p className="page-description">
                    {t(
                        "앱 설정만 기본값으로 되돌립니다. 경기 기록과 계정은 변경되지 않습니다.",
                    )}
                </p>
                <button
                    type="button"
                    onClick={handleReset}
                    disabled={busy !== null}
                >
                    {t("설정 초기화")}
                </button>
            </section>

            <section className="section-surface" aria-labelledby="legal-title">
                <h2 id="legal-title" className="section-surface__title">
                    {t("서비스 정보 및 법률 정책")}
                </h2>
                <UnofficialNotice />
                <p
                    className="page-description"
                    data-testid="settings-gpl-notice"
                >
                    {t(
                        "MDLogger는 GPL-3.0-or-later 라이선스로 배포되는 오픈소스 소프트웨어입니다.",
                    )}
                </p>
                <div className="settings-actions">
                    <Link to="/privacy" className="settings-link-button">
                        {t("개인정보 처리방침")}
                    </Link>
                    <Link to="/terms" className="settings-link-button">
                        {t("서비스 이용약관")}
                    </Link>
                    <a
                        href="/third-party-notices.txt"
                        className="settings-link-button"
                    >
                        {t("오픈소스 라이선스")}
                    </a>
                    <GitHubLink />
                </div>
            </section>

            <p className="build-version">
                {t("웹 버전: {version}", { version: CLIENT_VERSION })}
            </p>
        </section>
    );
}

function ToggleRow({
    label: rowLabel,
    description,
    checked,
    onChange,
}: {
    label: string;
    description: string;
    checked: boolean;
    onChange(value: boolean): void;
}) {
    return (
        <div className="toggle-row">
            <div className="toggle-row__text">
                <span className="field__label">{rowLabel}</span>
                <span className="toggle-row__description">{description}</span>
            </div>
            <label className="toggle-row__switch">
                <input
                    type="checkbox"
                    role="switch"
                    aria-label={rowLabel}
                    checked={checked}
                    onChange={(event) => onChange(event.target.checked)}
                />
            </label>
        </div>
    );
}
