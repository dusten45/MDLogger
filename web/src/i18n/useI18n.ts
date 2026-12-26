import { useCallback, useContext, useState } from "react";
import type { ThemeKeys } from "../decks/deckSelection";
import { SettingsContext } from "../settings/context";
import { parseUiLanguage, type UiLanguage } from "../settings/webSettings";
import { formatDeckName } from "./deckTranslations";
import { translateMessage } from "./messages";

export interface UseI18nResult {
    language: UiLanguage;
    setLanguage(language: UiLanguage): void;
    t(
        sourceText: string,
        params?: Readonly<Record<string, string | number>>,
    ): string;
    formatDeck(deckKey: string, themes?: ThemeKeys): string;
}

export function useI18n(): UseI18nResult {
    const context = useContext(SettingsContext);
    const [fallbackLang, setFallbackLang] = useState<UiLanguage>("ko");
    const language = parseUiLanguage(
        context ? context.settings?.ui_language : fallbackLang,
    );

    const setLanguage = useCallback(
        (next: UiLanguage) => {
            const parsed = parseUiLanguage(next);
            if (context) {
                context.updateSettings({ ui_language: parsed });
            } else {
                setFallbackLang(parsed);
            }
        },
        [context],
    );

    const t = useCallback(
        (
            sourceText: string,
            params?: Readonly<Record<string, string | number>>,
        ) => translateMessage(sourceText, language, params),
        [language],
    );

    const formatDeck = useCallback(
        (deckKey: string, themes?: ThemeKeys) => formatDeckName(deckKey, language, themes),
        [language],
    );

    return { language, setLanguage, t, formatDeck };
}

