// 덱 다국어 표시명 및 검색 별칭 사전 (데스크톱 `src/mdlogger/data/deck_translations.json`과 동일).
// 저장값(`my_deck`, `opp_deck`)은 항상 정본 한국어 덱 키를 유지하며, 화면 표시와 검색에만 사용한다.

import { parseUiLanguage, type UiLanguage } from "../settings/webSettings";

export interface DeckTranslationEntry {
    readonly en: string;
    readonly ja: string;
    readonly aliases: readonly string[];
}

export const DECK_TRANSLATIONS: Readonly<Record<string, DeckTranslationEntry>> =
    {
        K9VS: {
            en: "K9 Vanquish Soul",
            ja: "K9VS",
            aliases: ["K9 VS", "Vanquish Soul K9", "K9ヴァンキッシュ・ソウル"],
        },
        낙인: {
            en: "Branded",
            ja: "烙印",
            aliases: ["Branded Despia", "알버스", "데스피아", "烙印デスピア"],
        },
        낙인드테: {
            en: "Branded Dracotail",
            ja: "烙印ドラゴンテイル",
            aliases: ["낙인 드래곤테일", "Branded Dragontail", "Branded Dragon Tail", "烙印星辰", "烙印ドラテ"],
        },
        노르딕: {
            en: "Nordic",
            ja: "極星",
            aliases: ["Aesir", "극성", "극신", "極神"],
        },
        데먼야미: {
            en: "Fiendsmith Yummy",
            ja: "デモンスミスヤミー",
            aliases: ["데먼스미스 야미", "Fiendsmith Yammy"],
        },
        도그마티카: {
            en: "Dogmatika",
            ja: "ドラグマ",
            aliases: ["드래그마", "교단"],
        },
        드래곤테일: {
            en: "Dracotail",
            ja: "ドラゴンテイル",
            aliases: ["Dragontail", "Dragon Tail", "드테", "星辰", "ドラテ"],
        },
        라뷰린스: {
            en: "Labrynth",
            ja: "ラビュリンス",
            aliases: ["백은성", "라뷰"],
        },
        라이제올: {
            en: "Ryzeal",
            ja: "ライゼオル",
            aliases: ["제올"],
        },
        리시드: {
            en: "Odion",
            ja: "リシド",
            aliases: ["아누비스", "왕가의 신전", "Temple of the Kings"],
        },
        "마그넷 워리어": {
            en: "Magnet Warrior",
            ja: "磁石の戦士",
            aliases: ["자석의 전사", "마그넷"],
        },
        맬리스: {
            en: "Maliss",
            ja: "M∀LICE",
            aliases: ["M∀LICE", "멜리스", "말리스", "マリス"],
        },
        메멘토: {
            en: "Memento",
            ja: "メメント",
            aliases: ["명해합룡"],
        },
        문라이트: {
            en: "Lunalight",
            ja: "月光",
            aliases: ["루나라이트", "월광"],
        },
        미츠루기: {
            en: "Mitsurugi",
            ja: "巳剣",
            aliases: ["미검"],
        },
        미츠제올: {
            en: "Mitsurugi Ryzeal",
            ja: "巳剣ライゼオル",
            aliases: ["미츠루기 라이제올", "Ryzeal Mitsurugi"],
        },
        샐러맨그레이트: {
            en: "Salamangreat",
            ja: "転生炎獣",
            aliases: ["샐러맨", "전생염수"],
        },
        섬도희: {
            en: "Sky Striker",
            ja: "閃刀姫",
            aliases: ["섬도", "Sky Striker Ace", "閃刀"],
        },
        센츄리온: {
            en: "Centur-Ion",
            ja: "センチュリオン",
            aliases: ["Centurion"],
        },
        스네이크아이: {
            en: "Snake-Eye",
            ja: "スネークアイ",
            aliases: ["Snake Eye", "Snake-Eyes", "죄보", "스네이크아이즈", "뱀눈", "사안"],
        },
        "십이수 FTK": {
            en: "Zoodiac FTK",
            ja: "十二獣FTK",
            aliases: ["십이수 선공원턴", "Zoodiac"],
        },
        십이현람: {
            en: "Zoodiac Radiant Typhoon",
            ja: "十二獣絢嵐",
            aliases: ["십이수 현람"],
        },
        싱크론: {
            en: "Synchron",
            ja: "シンクロン",
            aliases: ["정크도플", "Junk Speeder"],
        },
        야레미: {
            en: "Solfachord Yummy",
            ja: "ドレミヤミー",
            aliases: ["도레미 야미"],
        },
        야미: {
            en: "Yummy",
            ja: "ヤミー",
            aliases: ["Yammy"],
        },
        "야미 트라게": {
            en: "Yummy Tri-Brigade",
            ja: "ヤミー鉄獣",
            aliases: ["야미 트라이브리게이드", "Tri-Brigade Yummy"],
        },
        야미츠루기: {
            en: "Yummy Mitsurugi",
            ja: "ヤミー巳剣",
            aliases: ["야미 미츠루기", "Mitsurugi Yummy"],
        },
        에니아크래프트: {
            en: "Enneacraft",
            ja: "糾罪巧",
            aliases: ["규죄교"],
        },
        엑소시스터: {
            en: "Exosister",
            ja: "エクソシスター",
            aliases: ["엑소"],
        },
        엘펜노츠: {
            en: "Elfnote",
            ja: "エルフェンノーツ",
            aliases: ["요성", "엘펜", "耀聖", "Elvennotes", "Elfnotes"],
        },
        엘펜숲: {
            en: "Elfnote White Forest",
            ja: "エルフェンノーツ白き森",
            aliases: ["엘펜노츠 하얀 숲", "White Forest Elfnote", "White Forest Elvennotes", "Elvennotes White Forest", "耀聖白き森"],
        },
        엘펜튠: {
            en: "Elfnote Kewl Tune",
            ja: "エルフェンノーツキラーチューン",
            aliases: ["엘펜노츠 킬러튠", "KT Elfnote", "Elfnote Killer Tune", "Elvennotes Killer Tune", "耀聖キラーチューン", "エルフェンキラチュ", "エルフーン"],
        },
        염왕: {
            en: "Fire King",
            ja: "炎王",
            aliases: ["Fire Kings", "염왕 스네이크아이"],
        },
        오르페골: {
            en: "Orcust",
            ja: "オルフェゴール",
            aliases: ["오르페"],
        },
        원석백룡: {
            en: "Primite Blue-Eyes",
            ja: "原石青眼",
            aliases: ["Blue-Eyes", "백룡", "푸른 눈", "青眼"],
        },
        유벨: {
            en: "Yubel",
            ja: "ユベル",
            aliases: ["데먼 유벨", "Fiendsmith Yubel"],
        },
        "천년 고티스": {
            en: "Millennium Ghoti",
            ja: "千年ゴーティス",
            aliases: ["고티스", "Ghoti"],
        },
        "천년 사안": {
            en: "Millennium Fiendsmith Snake-Eye",
            ja: "千年スネークアイ",
            aliases: ["천년사안", "천년뱀눈", "천년 데먼스미스 스네이크아이", "Millennium Snake-Eye", "Millennium Snake-Eyes", "Millennium Fiendsmith Snake-Eyes", "千スネ", "千年デモンスミススネークアイ"],
        },
        천배룡: {
            en: "Tenpai Dragon",
            ja: "天盃龍",
            aliases: ["Tenpai", "천배"],
        },
        초중무사: {
            en: "Superheavy Samurai",
            ja: "超重武者",
            aliases: ["SHS", "초중"],
        },
        크리스트론: {
            en: "Crystron",
            ja: "クリストロン",
            aliases: ["수정기교"],
        },
        크샤트리라: {
            en: "Kashtira",
            ja: "クシャトリラ",
            aliases: ["크샤"],
        },
        킬러튠: {
            en: "Kewl Tune",
            ja: "キラーチューン",
            aliases: ["킬튠", "Killer Tune", "KT", "キラチュ"],
        },
        티아라멘츠: {
            en: "Tearlaments",
            ja: "ティアラメンツ",
            aliases: ["티아라", "사세괴"],
        },
        "하얀 숲": {
            en: "White Forest",
            ja: "白き森",
            aliases: ["하얀숲"],
        },
        "해황 머메일": {
            en: "Atlantean Mermail",
            ja: "海皇水精鱗",
            aliases: ["머메일", "해황", "Mermail Atlantean"],
        },
        현람: {
            en: "Radiant Typhoon",
            ja: "絢嵐",
            aliases: ["싸이크론"],
        },
        현람섬도: {
            en: "Radiant Typhoon Sky Striker",
            ja: "絢嵐閃刀姫",
            aliases: ["현람 섬도희"],
        },
        "후공 젬나": {
            en: "Blind Second Gem-Knight",
            ja: "後攻ジェムナイト",
            aliases: ["젬나이트", "Gem-Knight"],
        },
        히어로: {
            en: "HERO",
            ja: "HERO",
            aliases: ["엘리멘틀 히어로", "Elemental HERO", "데스티니 히어로"],
        },
        기타: {
            en: "Other",
            ja: "その他",
            aliases: ["Others", "Misc"],
        },
        비공개: {
            en: "Private",
            ja: "非公開",
            aliases: ["Hidden", "Unknown"],
        },
    };

/** 정본 한국어 덱 키에 대한 활성 언어 표시명을 반환한다. 사전에 없으면 원문 키를 반환한다. */
export function formatDeckName(
    deckKey: string,
    language: UiLanguage | string | undefined = "ko",
): string {
    const cleaned = deckKey.trim();
    if (!cleaned) {
        return "";
    }
    const lang = parseUiLanguage(language);
    if (lang === "ko") {
        return cleaned;
    }
    const entry = DECK_TRANSLATIONS[cleaned];
    if (!entry) {
        return cleaned;
    }
    const localized = lang === "en" ? entry.en : entry.ja;
    return localized || cleaned;
}

/** 정본 한국어 덱 키에 연결된 모든 다국어 표시명과 검색 별칭 목록을 반환한다. */
export function getDeckSearchTerms(deckKey: string): string[] {
    const cleaned = deckKey.trim();
    if (!cleaned) {
        return [];
    }
    const terms: string[] = [cleaned];
    const entry = DECK_TRANSLATIONS[cleaned];
    if (entry) {
        for (const item of [entry.en, entry.ja, ...entry.aliases]) {
            const candidate = item.trim();
            if (candidate && !terms.includes(candidate)) {
                terms.push(candidate);
            }
        }
    }
    return terms;
}

function normalizeDeckSearch(value: string): string {
    return value.normalize("NFKC").trim().toLowerCase();
}

export function matchesDeckSearch(deckKey: string, query: string): boolean {
    const needle = normalizeDeckSearch(query);
    return !needle || getDeckSearchTerms(deckKey).some((term) =>
        normalizeDeckSearch(term).includes(needle),
    );
}

/** 사용자 입력(표시명, 별칭, 원문)을 정본 한국어 덱 키로 역매핑한다. */
export function resolveDeckInput(
    text: string,
    candidates?: readonly string[],
    language: UiLanguage | string | undefined = "ko",
): string {
    const cleaned = text.trim();
    if (!cleaned) {
        return "";
    }
    const lowered = cleaned.toLowerCase();
    const lang = parseUiLanguage(language);
    const pool =
        candidates && candidates.length > 0
            ? candidates
            : Object.keys(DECK_TRANSLATIONS);

    for (const deck of pool) {
        if (deck.toLowerCase() === lowered) {
            return deck;
        }
    }
    for (const deck of pool) {
        if (formatDeckName(deck, lang).toLowerCase() === lowered) {
            return deck;
        }
    }
    for (const deck of pool) {
        for (const term of getDeckSearchTerms(deck)) {
            if (term.toLowerCase() === lowered) {
                return deck;
            }
        }
    }
    for (const deck of pool) {
        for (const term of getDeckSearchTerms(deck)) {
            if (term.toLowerCase().includes(lowered)) {
                return deck;
            }
        }
    }
    return cleaned;
}
