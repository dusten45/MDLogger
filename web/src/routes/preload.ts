import type { ComponentType } from "react";

// Remember a resolved module as well as an in-flight import. A cold deep link
// can then mount as soon as the chunk arrives, without a Suspense retry delay.
function screen(importPage: () => Promise<ComponentType>) {
    let page: ComponentType | undefined;
    let pending: Promise<ComponentType> | undefined;
    return {
        current: () => page,
        load: () => pending ??= importPage().then(component => {
            page = component;
            return component;
        }).catch(error => {
            pending = undefined;
            throw error;
        }),
    };
}

export const screens = {
    "/stats": screen(() => import("./StatsPage").then(m => m.StatsPage)),
    "/history": screen(() => import("./HistoryPage").then(m => m.HistoryPage)),
    "/settings": screen(() => import("./SettingsPage").then(m => m.SettingsPage)),
    "/privacy": screen(() => import("./PrivacyPolicyPage").then(m => m.PrivacyPolicyPage)),
    "/terms": screen(() => import("./TermsPage").then(m => m.TermsPage)),
};

// Warm code only. Protected requests still begin inside the authenticated route.
export function preload(path: string) {
    if (Object.prototype.hasOwnProperty.call(screens, path)) {
        void screens[path as keyof typeof screens].load().catch(() => { /* Retry on navigation. */ });
    }
}
