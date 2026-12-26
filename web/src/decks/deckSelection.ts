import bundled from "./decks.json";

export const special = ["기타", "비공개"];

// JS's default UTF-16 ordering differs from Python for non-BMP characters.
export function byCodePoint(a: string, b: string): number {
    const x = Array.from(a);
    const y = Array.from(b);
    for (let i = 0; i < Math.min(x.length, y.length); i++) {
        const difference = x[i].codePointAt(0)! - y[i].codePointAt(0)!;
        if (difference) return difference;
    }
    return x.length - y.length;
}

export function serializeDeck(keys: Iterable<string>): string {
    return [...new Set(keys)].sort(byCodePoint).join(" ");
}

export function normalizeCatalog(themes: readonly string[]): string[] {
    const keys = new Set(themes.map(key => key.trim()).filter(Boolean));
    for (const key of special) keys.delete(key);
    return [...special, ...[...keys].sort(byCodePoint)];
}

export const bundledThemes = normalizeCatalog(bundled);

export function catalogOverlaps(themes: readonly string[]) {
    return themes.flatMap(name => themes.filter(key => name.startsWith(key + " ")).map(key => [key, name]));
}

export type ThemeKeys = readonly string[] | ReadonlySet<string>;

export function parseDeck(value: string, themes: ThemeKeys = bundledThemes): string[] {
    if (!value) return [];
    const keys = "has" in themes ? themes : new Set(themes);
    const results: string[][] = [];
    function visit(start: number, selected: string[]) {
        for (let end = start; end <= value.length && results.length < 2; end++) {
            if (end !== value.length && value[end] !== " ") continue;
            const key = value.slice(start, end);
            if (!keys.has(key) || byCodePoint(key, selected[selected.length - 1] ?? "") <= 0) continue;
            if (end === value.length) results.push([...selected, key]);
            else visit(end + 1, [...selected, key]);
        }
    }
    visit(0, []);
    return results.length === 1 ? results[0] : [];
}
