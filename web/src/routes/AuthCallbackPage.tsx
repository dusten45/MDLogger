import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { AuthUnavailable } from "../components/AuthUnavailable";
import { classifyAuthLinkError, classifyOperationError } from "../i18n/errors";
import { useI18n } from "../i18n/useI18n";

// 이메일 인증·비밀번호 재설정 콜백 (spec §6).
// detectSessionInUrl이 URL의 인증 토큰을 처리하므로, 세션 확정 후 이동만 한다.
export function AuthCallbackPage() {
    const { session, loading, authError, retrySession } = useAuth();
    const { t } = useI18n();
    const { search, hash } = useLocation();

    if (loading) {
        return (
            <p className="auth-loading" role="status">
                {t("인증 처리 중...")}
            </p>
        );
    }
    if (authError) {
        return <AuthUnavailable onRetry={retrySession} />;
    }
    if (session) {
        return <Navigate to="/" replace />;
    }
    const verificationFailure =
        classifyAuthLinkError("verifyEmail", search, hash) ??
        classifyOperationError("verifyEmail", null);
    return <Navigate to="/login" state={{ verificationFailure }} replace />;
}
