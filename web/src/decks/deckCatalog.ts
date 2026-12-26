import { getSupabaseClient } from "../lib/supabase";
import { bundledThemes, catalogOverlaps, normalizeCatalog } from "./deckSelection";

let lastGood = bundledThemes;

export function activeThemes(): readonly string[] {
    return lastGood;
}

export function readCatalog(response: unknown, previous: string[]): string[] {
    if (!response || typeof response !== "object" || !("catalog" in response)
        || response.catalog !== "themes-1" || !("decks" in response)
        || !Array.isArray(response.decks) || response.decks.length > 500
        || !response.decks.includes("비공개")
        || !response.decks.every(name => typeof name === "string"
            && Array.from(name).length <= 200 && /^\S+( \S+)*$/u.test(name))) return previous;
    const keys = normalizeCatalog(response.decks);
    if (keys.length > 500 || !previous.every(key => keys.includes(key)) || catalogOverlaps(keys).length) return previous;
    return keys;
}

export async function fetchDecks(isCurrent: () => boolean): Promise<string[]> {
    if (import.meta.env.VITE_THEME_CATALOG_ENABLED === "false") return bundledThemes;
    try {
        const { data, error } = await getSupabaseClient().functions.invoke("deck-catalog", { method: "GET" });
        if (!error && isCurrent()) lastGood = readCatalog(data, lastGood);
    } catch {
        // The last validated catalog remains usable on network failure.
    }
    return lastGood;
}
