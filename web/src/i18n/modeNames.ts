import type { UiLanguage } from "../settings/webSettings";
import { translateMessage } from "./messages";

export function formatModeName(name: string, language: UiLanguage): string {
    if (language === "ko") {
        return name;
    }
    const monthly = /^(\d{2}|20\d{2})\.(0[1-9]|1[0-2]) (랭크|랭크전|레이팅|레이팅전|점수전|DC컵|듀얼리스트 컵)$/.exec(name);
    if (monthly?.[0] === name) {
        const year = Number(monthly[1]) + (monthly[1].length === 2 ? 2000 : 0);
        const month = Number(monthly[2]);
        const season = new Intl.DateTimeFormat(language, {
            year: "numeric",
            month: "short",
            timeZone: "UTC",
        }).format(Date.UTC(year, month - 1));
        return translateMessage("{season} {mode}", language, {
            season,
            mode: formatModeName(monthly[3], language),
        });
    }
    const qualifier = /^(\d{4}) (?:WCQ|월드 챔피언십 예선)$/.exec(name);
    if (qualifier?.[0] === name) {
        return translateMessage("{year} WCQ", language, { year: qualifier[1] });
    }
    switch (name) {
        case "랭크":
        case "랭크전":
            return translateMessage("랭크전", language);
        case "레이팅":
        case "레이팅전":
            return translateMessage("레이팅전", language);
        case "DC컵":
        case "듀얼리스트 컵":
            return translateMessage("듀얼리스트 컵", language);
        case "WCQ":
        case "월드 챔피언십 예선":
            return translateMessage("월드 챔피언십 예선", language);
        case "점수전":
            return translateMessage(name, language);
        default:
            return name;
    }
}
