import { Fragment, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../auth/useAuth";
import { useI18n } from "../i18n/useI18n";
import { AuthUnavailable } from "./AuthUnavailable";

// 미로그인 사용자는 경기·통계·설정 URL 접근 시 로그인 화면으로 이동한다 (spec §5.2).
export function RequireAuth({ children }: { children: ReactNode }) {
    const { session, sessionGeneration, loading, authError, retrySession } = useAuth();
    const { t } = useI18n();
    const location = useLocation();

    if (loading) {
        return (
            <p className="auth-loading" role="status">
                {t("인증 확인 중...")}
            </p>
        );
    }
    if (authError) {
        return <AuthUnavailable onRetry={retrySession} />;
    }
    if (!session) {
        return <Navigate to="/login" state={{ from: location }} replace />;
    }
    return <Fragment key={`${session.user.id}:${sessionGeneration}`}>{children}</Fragment>;
}

