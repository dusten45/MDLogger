import type { UiLanguage } from "../settings/webSettings";
import { SITE_METADATA } from "./siteMetadata";

export function applyDocumentLocale(language: UiLanguage): void {
    if (typeof document === "undefined") {
        return;
    }
    const metadata = SITE_METADATA[language];
    document.documentElement.lang = language;
    document.querySelector<HTMLMetaElement>('meta[name="description"]')?.setAttribute("content", metadata.description);
    const manifest = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
    const href = `/${metadata.manifest}`;
    if (manifest && manifest.getAttribute("href") !== href) {
        manifest.setAttribute("href", href);
    }
}
