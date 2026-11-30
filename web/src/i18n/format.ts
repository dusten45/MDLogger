import type { UiLanguage } from "../settings/webSettings";

const LOCALES = { ko: "ko-KR", en: "en-US", ja: "ja-JP" } as const;

const DATE_FORMATS = {
    full: { year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit" },
    short: { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" },
} as const satisfies Record<string, Intl.DateTimeFormatOptions>;

const dateFormatters = new Map<string, Intl.DateTimeFormat>();

export function formatPlayedAt(
    value: string,
    language: UiLanguage,
    variant: keyof typeof DATE_FORMATS = "full",
): string {
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/.test(value)) {
        return value;
    }
    // UTC is only a formatting anchor. The stored wall-clock time has no timezone.
    const date = new Date(`${value}Z`);
    if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 16) !== value.slice(0, 16)) {
        return value;
    }
    const key = `${language}:${variant}`;
    let formatter = dateFormatters.get(key);
    if (!formatter) {
        formatter = new Intl.DateTimeFormat(LOCALES[language], {
            ...DATE_FORMATS[variant],
            timeZone: "UTC",
        });
        dateFormatters.set(key, formatter);
    }
    return formatter.format(date);
}

export function formatNumber(
    value: number,
    language: UiLanguage,
    options?: Intl.NumberFormatOptions,
): string {
    return value.toLocaleString(LOCALES[language], options);
}
