import { useEffect, useState, type ComponentType } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthProvider";
import { SettingsProvider } from "./settings/SettingsProvider";
import { AppShell } from "./components/AppShell";
import { RequireAuth } from "./components/RequireAuth";
import { AuthCallbackPage } from "./routes/AuthCallbackPage";
import { LoginPage } from "./routes/LoginPage";
import { RecordPage } from "./routes/RecordPage";
import { screens } from "./routes/preload";
import { RecordProvider } from "./games/RecordProvider";
import { useI18n } from "./i18n/useI18n";

function DeferredPage({ path }: { path: keyof typeof screens }) {
    const { t } = useI18n();
    const screen = screens[path];
    const [Page, setPage] = useState<ComponentType | undefined | null>(screen.current);
    useEffect(() => {
        if (Page !== undefined) return;
        let current = true;
        screen.load().then(component => {
            if (current) setPage(() => component);
        }).catch(() => { if (current) setPage(null); });
        return () => { current = false; };
    }, [Page, screen]);
    if (Page) return <Page />;
    if (Page === null) return <div className="auth-loading" role="alert">
        <p>{t("네트워크 연결을 확인한 뒤 다시 시도해 주세요.")}</p>
        <button type="button" onClick={() => window.location.reload()}>{t("새로고침")}</button>
    </div>;
    return <p className="auth-loading" role="status">{t("불러오는 중...")}</p>;
}

export default function App() {
    return (
        <SettingsProvider>
            <AuthProvider>
                <BrowserRouter>
                    <RecordProvider>
                        <Routes>
                            <Route
                                element={
                                    <RequireAuth>
                                        <AppShell />
                                    </RequireAuth>
                                }
                            >
                                <Route index element={<RecordPage />} />
                                <Route path="stats" element={<DeferredPage key="stats" path="/stats" />} />
                                <Route path="history" element={<DeferredPage key="history" path="/history" />} />
                                <Route path="settings" element={<DeferredPage key="settings" path="/settings" />} />
                            </Route>
                            <Route path="login" element={<LoginPage />} />
                            <Route path="privacy" element={<DeferredPage key="privacy" path="/privacy" />} />
                            <Route path="terms" element={<DeferredPage key="terms" path="/terms" />} />
                            <Route
                                path="auth/callback"
                                element={<AuthCallbackPage />}
                            />
                            <Route path="*" element={<Navigate to="/" replace />} />
                        </Routes>
                    </RecordProvider>
                </BrowserRouter>
            </AuthProvider>
        </SettingsProvider>
    );
}
