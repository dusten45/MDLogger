import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { AuthUnavailable } from "../components/AuthUnavailable";
import { GitHubLink } from "../components/GitHubLink";
import { UnofficialNotice } from "../components/UnofficialNotice";
import {
    classifyAuthLinkError,
    classifyOperationError,
    formatOperationError,
    type OperationError,
} from "../i18n/errors";
import { useI18n } from "../i18n/useI18n";
import { UI_LANGUAGE_OPTIONS } from "../settings/webSettings";

type Mode = "login" | "signup" | "reset";

// 로그인 화면 (spec §6). 이메일/비밀번호 로그인·회원가입·비밀번호 재설정.
// 비밀번호 재설정 링크로 진입하면(PASSWORD_RECOVERY) 새 비밀번호 폼을 보여준다.
export function LoginPage() {
    const {
        session,
        loading,
        recovery,
        signIn,
        signUp,
        resetPassword,
        updatePassword,
        clearRecovery,
        authError,
        retrySession,
    } = useAuth();
    const { language: activeLang, setLanguage, t } = useI18n();
    const navigate = useNavigate();
    const { search, hash, state } = useLocation();

    const [mode, setMode] = useState<Mode>("login");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [ageConsent, setAgeConsent] = useState(false);
    const [termsConsent, setTermsConsent] = useState(false);
    const [privacyConsent, setPrivacyConsent] = useState(false);
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState<string | null>(null);
    const [error, setError] = useState<OperationError | "consent" | null>(() => {
        const verification = (state as { verificationFailure?: OperationError } | null)?.verificationFailure;
        if (verification?.operation === "verifyEmail") return verification;
        const failure = classifyAuthLinkError("openRecoveryLink", search, hash);
        // If PKCE could not exchange the code (for example, in a different browser),
        // the SDK can leave the code in the URL without an explicit error_code.
        return failure ?? (new URLSearchParams(search).has("code")
            ? classifyOperationError("openRecoveryLink", null) : null);
    });

    if (loading) {
        return (
            <p className="auth-loading" role="status">
                {t("인증 확인 중...")}
            </p>
        );
    }
    if (session && !recovery) {
        return <Navigate to="/" replace />;
    }
    if (authError) {
        return <AuthUnavailable onRetry={retrySession} />;
    }

    const visibleError = recovery && error !== "consent" && error?.operation === "openRecoveryLink"
        ? null : error;

    async function handleSubmit(event: FormEvent) {
        event.preventDefault();
        if (busy) return;
        setError(null);
        setMessage(null);

        const operation = recovery ? "updatePassword"
            : mode === "reset" ? "requestPasswordReset"
            : mode === "signup" ? "signUp" : "signIn";
        if (operation === "signUp" && (!ageConsent || !termsConsent || !privacyConsent)) {
            setError("consent");
            return;
        }

        setBusy(true);
        try {
            switch (operation) {
                case "updatePassword": {
                    const { error } = await updatePassword(password);
                    if (error) throw error;
                    clearRecovery();
                    navigate("/", { replace: true });
                    break;
                }
                case "requestPasswordReset": {
                    const { error } = await resetPassword(email);
                    if (error) throw error;
                    setMessage("비밀번호 재설정 링크를 보냈습니다. 이메일을 확인해 주세요.");
                    break;
                }
                case "signUp": {
                    const { error, needsConfirmation } = await signUp(email, password);
                    if (error) throw error;
                    if (needsConfirmation) {
                        setMessage("이메일 인증 링크를 보냈습니다. 이메일을 확인해 주세요.");
                    }
                    break;
                }
                case "signIn": {
                    const { error } = await signIn(email, password);
                    if (error) throw error;
                    break;
                }
            }
        } catch (failure) {
            setError(classifyOperationError(operation, failure));
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="auth-page">
            <h1 className="page-title">MDLogger</h1>

            <div className="segmented" role="group" aria-label={t("언어")}>
                {UI_LANGUAGE_OPTIONS.map((option) => (
                    <button
                        key={option.value}
                        type="button"
                        lang={option.value}
                        className={
                            activeLang === option.value
                                ? "segmented__button segmented__button--active"
                                : "segmented__button"
                        }
                        aria-pressed={activeLang === option.value}
                        onClick={() => setLanguage(option.value)}
                    >
                        {option.label}
                    </button>
                ))}
            </div>

            {recovery ? (
                <form className="auth-form" onSubmit={handleSubmit}>
                    <h2 className="section-title">{t("새 비밀번호 설정")}</h2>
                    <label className="auth-field">
                        {t("새 비밀번호")}
                        <input
                            type="password"
                            value={password}
                            onChange={(event) =>
                                setPassword(event.target.value)
                            }
                            required
                            minLength={6}
                            autoComplete="new-password"
                        />
                    </label>
                    <button type="submit" disabled={busy}>
                        {busy ? t("처리 중...") : t("비밀번호 변경")}
                    </button>
                </form>
            ) : (
                <form className="auth-form" onSubmit={handleSubmit}>
                    <div
                        className="auth-tabs"
                        role="group"
                        aria-label={t("인증 방식")}
                    >
                        <button
                            type="button"
                            className={
                                mode === "login"
                                    ? "auth-tab auth-tab--active"
                                    : "auth-tab"
                            }
                            aria-pressed={mode === "login"}
                            onClick={() => {
                                setMode("login");
                                setError(null);
                                setMessage(null);
                            }}
                        >
                            {t("로그인")}
                        </button>
                        <button
                            type="button"
                            className={
                                mode === "signup"
                                    ? "auth-tab auth-tab--active"
                                    : "auth-tab"
                            }
                            aria-pressed={mode === "signup"}
                            onClick={() => {
                                setMode("signup");
                                setAgeConsent(false);
                                setTermsConsent(false);
                                setPrivacyConsent(false);
                                setError(null);
                                setMessage(null);
                            }}
                        >
                            {t("회원가입")}
                        </button>
                    </div>

                    {mode === "reset" ? (
                        <>
                            <h2 className="section-title">
                                {t("비밀번호 재설정")}
                            </h2>
                            <label className="auth-field">
                                {t("이메일")}
                                <input
                                    type="email"
                                    value={email}
                                    onChange={(event) =>
                                        setEmail(event.target.value)
                                    }
                                    required
                                    autoComplete="email"
                                />
                            </label>
                            <button type="submit" disabled={busy}>
                                {busy
                                    ? t("보내는 중...")
                                    : t("재설정 링크 보내기")}
                            </button>
                            <button
                                type="button"
                                className="auth-link"
                                onClick={() => {
                                    setMode("login");
                                    setError(null);
                                    setMessage(null);
                                }}
                            >
                                {t("로그인으로 돌아가기")}
                            </button>
                        </>
                    ) : (
                        <>
                            <label className="auth-field">
                                {t("이메일")}
                                <input
                                    type="email"
                                    value={email}
                                    onChange={(event) =>
                                        setEmail(event.target.value)
                                    }
                                    required
                                    autoComplete="email"
                                />
                            </label>
                            <label className="auth-field">
                                {t("비밀번호")}
                                <input
                                    type="password"
                                    value={password}
                                    onChange={(event) =>
                                        setPassword(event.target.value)
                                    }
                                    required
                                    minLength={6}
                                    autoComplete={
                                        mode === "signup"
                                            ? "new-password"
                                            : "current-password"
                                    }
                                />
                            </label>
                            {mode === "signup" ? (
                                <div
                                    className="auth-consents"
                                    role="group"
                                    aria-label={t("회원가입 필수 동의")}
                                >
                                    <label className="auth-consent-item">
                                        <input
                                            type="checkbox"
                                            checked={ageConsent}
                                            onChange={(event) =>
                                                setAgeConsent(
                                                    event.target.checked,
                                                )
                                            }
                                        />
                                        <span>
                                            {t("[필수] 만 14세 이상입니다")}
                                        </span>
                                    </label>
                                    <label className="auth-consent-item">
                                        <input
                                            type="checkbox"
                                            checked={termsConsent}
                                            onChange={(event) =>
                                                setTermsConsent(
                                                    event.target.checked,
                                                )
                                            }
                                        />
                                        <span>
                                            {t("[필수]")}{" "}
                                            <ConsentText
                                                to="/terms"
                                                policy={t("이용약관")}
                                                sentence={t("{policy}에 동의합니다", { policy: "{policy}" })}
                                            />
                                        </span>
                                    </label>
                                    <label className="auth-consent-item">
                                        <input
                                            type="checkbox"
                                            checked={privacyConsent}
                                            onChange={(event) =>
                                                setPrivacyConsent(
                                                    event.target.checked,
                                                )
                                            }
                                        />
                                        <span>
                                            {t("[필수]")}{" "}
                                            <ConsentText
                                                to="/privacy"
                                                policy={t("개인정보 처리방침")}
                                                sentence={t(
                                                    "{policy}(개인정보 수집·이용 및 국외 이전)에 동의합니다",
                                                    { policy: "{policy}" },
                                                )}
                                            />
                                        </span>
                                    </label>
                                </div>
                            ) : null}
                            <button type="submit" disabled={busy}>
                                {busy
                                    ? t("처리 중...")
                                    : mode === "signup"
                                      ? t("회원가입")
                                      : t("로그인")}
                            </button>
                            {mode === "signup" ? (
                                <p className="auth-legal-notice">
                                    {t(
                                        "본 서비스는 만 14세 이상만 이용 가능하며, 회원가입 시 서비스 이용약관 및 개인정보 처리방침에 동의해야 합니다.",
                                    )}
                                </p>
                            ) : null}
                            {mode === "login" ? (
                                <button
                                    type="button"
                                    className="auth-link"
                                    onClick={() => {
                                        setMode("reset");
                                        setError(null);
                                        setMessage(null);
                                    }}
                                >
                                    {t("비밀번호를 잊으셨나요?")}
                                </button>
                            ) : null}
                        </>
                    )}
                </form>
            )}

            {visibleError ? (
                <p className="auth-error" role="alert">
                    {visibleError === "consent"
                        ? t("필수 약관 및 만 14세 이상 확인에 모두 동의해 주세요.")
                        : formatOperationError(visibleError, activeLang)}
                </p>
            ) : null}
            {message ? (
                <p className="auth-message" role="status">
                    {t(message)}
                </p>
            ) : null}

            <UnofficialNotice />

            <footer className="auth-footer">
                <div className="auth-footer-links">
                    <Link to="/privacy">{t("개인정보 처리방침")}</Link>
                    <span aria-hidden="true">·</span>
                    <Link to="/terms">{t("이용약관")}</Link>
                    <span aria-hidden="true">·</span>
                    <a href="/third-party-notices.txt">
                        {t("오픈소스 라이선스")}
                    </a>
                </div>
                <GitHubLink />
            </footer>
        </div>
    );
}

function ConsentText({ to, policy, sentence }: {
    to: string;
    policy: string;
    sentence: string;
}) {
    const [before, after] = sentence.split("{policy}");
    return (
        <>
            {before}
            <Link to={to}>{policy}</Link>
            {after}
        </>
    );
}
