import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom";
import { createServer } from "vite";

const vite = await createServer({
    configFile: false,
    envDir: false,
    cacheDir: process.env.MDLOGGER_OFFLINE_RUN,
    optimizeDeps: { noDiscovery: true, include: [] },
    server: { middlewareMode: true, watch: null, hmr: false, ws: false },
});
after(() => vite.close());

const locales = ["ko", "en", "ja"];
const load = (name) => vite.ssrLoadModule(`/src/${name}`);

test("each catalog message has a translation with the same variables", async () => {
    const { extractPlaceholders, MESSAGE_CATALOG, translateMessage } = await load("i18n/messages.ts");
    for (const [source, copy] of Object.entries(MESSAGE_CATALOG)) {
        for (const language of locales) {
            assert.ok(copy[language].trim(), `${language}: ${source}`);
            assert.deepEqual(extractPlaceholders(copy[language]), extractPlaceholders(source), `${language}: ${source}`);
        }
    }
    assert.equal(translateMessage("기록", "unknown"), "기록");
    const safari = "iPhone 또는 iPad에서 Safari의 공유 버튼을 누른 다음 ‘홈 화면에 추가’를 선택하세요.";
    const browser = "브라우저 메뉴에서 ‘앱 설치’ 또는 ‘홈 화면에 추가’를 선택해 MDLogger를 설치하세요.";
    assert.match(translateMessage(safari, "en"), /tap the Share button in Safari, then choose “Add to Home Screen”/);
    assert.match(translateMessage(browser, "en"), /choose “Install app” or “Add to Home Screen”/);
    assert.equal(translateMessage("{policy}에 동의합니다", "en", { policy: "Terms of Service" }), "I agree to the Terms of Service");
});

test("only known mode and deck names are localized; match times remain wall-clock values", async () => {
    const { formatModeName } = await load("i18n/modeNames.ts");
    const { formatPlayedAt, formatNumber } = await load("i18n/format.ts");
    const { formatDeckName, matchesDeckSearch } = await load("i18n/deckTranslations.ts");
    assert.equal(formatModeName("26.08 DC컵", "ko"), "26.08 DC컵");
    assert.equal(formatModeName("26.08 DC컵", "en"), "Duelist Cup (Aug 2026)");
    assert.equal(formatModeName("26.08 DC컵", "ja"), "デュエリストカップ 2026年8月");
    assert.equal(formatModeName("2026 WCQ", "ja"), "WCS2026予選");
    assert.equal(formatModeName("26.08 사내 대회", "ja"), "26.08 사내 대회");
    assert.equal(formatModeName("기록", "en"), "기록");
    assert.equal(formatModeName("26.13 DC컵", "en"), "26.13 DC컵");
    const raw = "2026-08-31T23:59:45";
    assert.match(formatPlayedAt(raw, "en"), /Aug 31, 2026.*11:59:45.*PM/);
    assert.match(formatPlayedAt(raw, "ja"), /2026年8月31日.*23:59:45/);
    assert.equal(formatPlayedAt("unknown", "en"), "unknown");
    assert.equal(formatPlayedAt("2026-02-30T23:59:45", "en"), "2026-02-30T23:59:45");
    assert.equal(formatNumber(12345, "ja"), "12,345");

    const keys = ["스네이크아이", "라뷰린스", "직접 등록한 덱"];
    assert.equal(formatDeckName(keys[0], "ja"), "スネークアイ");
    assert.deepEqual(keys.filter((key) => matchesDeckSearch(key, "Ｓｎａｋｅ　Ｅｙｅ")), ["스네이크아이"]);
    assert.deepEqual(keys.filter((key) => matchesDeckSearch(key, "スネークアイ")), ["스네이크아이"]);
    assert.equal(formatDeckName(keys[2], "en"), keys[2]);
});

test("desktop and web use the same names and aliases for the canonical deck keys", async () => {
    const { DECK_TRANSLATIONS } = await load("i18n/deckTranslations.ts");
    const desktopCatalog = new URL("../../src/mdlogger/data/deck_translations.json", import.meta.url);
    const { decks } = JSON.parse(await readFile(desktopCatalog, "utf8"));
    assert.deepEqual(DECK_TRANSLATIONS, decks);
    assert.equal(decks["드래곤테일"].en, "Dracotail");
    assert.equal(decks["엘펜노츠"].en, "Elfnote");
});

test("community deck names and aliases keep the original Korean keys", async () => {
    const { formatDeckName, matchesDeckSearch } = await load("i18n/deckTranslations.ts");
    for (const [key, en, ja, alias] of [
        ["킬러튠", "Kewl Tune", "キラーチューン", "Killer Tune"],
        ["엘펜튠", "Elfnote Kewl Tune", "エルフェンノーツキラーチューン", "エルフーン"],
        ["천년 사안", "Millennium Fiendsmith Snake-Eye", "千年スネークアイ", "千スネ"],
        ["낙인드테", "Branded Dracotail", "烙印ドラゴンテイル", "烙印ドラテ"],
        ["백아", "Winter Raven", "白鴉", "White Crow"],
        ["크라운클랜", "Clown Crew", "道化の一座", "クラウンクラン"],
        ["팬혐맬", "Phantom Knights Radiant Typhoon Maliss", "幻影騎士団＋絢嵐＋M∀LICE", "絢嵐マリス"],
    ]) {
        assert.equal(formatDeckName(key, "ko"), key);
        assert.equal(formatDeckName(key, "en"), en);
        assert.equal(formatDeckName(key, "ja"), ja);
        for (const query of [en, ja, alias]) assert.ok(matchesDeckSearch(key, query), query);
    }
    assert.ok(!matchesDeckSearch("천년 사안", "Evil Eye"));
    assert.ok(!matchesDeckSearch("천년 사안", "呪眼"));
});

test("errors retain recovery advice without exposing server text", async () => {
    const { classifyAuthLinkError, classifyOperationError, formatOperationError } = await load("i18n/errors.ts");
    const notice = (operation, metadata, language) => formatOperationError(classifyOperationError(operation, metadata), language);
    assert.match(notice("signIn", { code: "invalid_credentials" }, "ja"), /メールアドレスまたはパスワードが正しくありません/);
    assert.match(notice("confirmGameSave", { status: 0 }, "en"), /same request/i);
    assert.match(notice("updateGame", { code: "game_conflict" }, "en"), /another device/i);
    for (const language of locales) {
        const localized = notice("deleteGame", { message: "mock server internals" }, language);
        assert.ok(localized.length > 0);
        assert.doesNotMatch(localized, /mock server internals/);
    }
    const expired = classifyAuthLinkError("openRecoveryLink", "?error_code=otp_expired", "");
    assert.match(formatOperationError(expired, "en"), /new reset link/i);
});

test("the browser keeps language locally and older or invalid preferences default to Korean", async () => {
    const { DEFAULT_SETTINGS, DEVICE_KEYS, LocalStorageSettingsStore, parseSettings, PREFERENCE_KEYS } = await load("settings/webSettings.ts");
    const entries = new Map();
    globalThis.window = {
        localStorage: {
            getItem: (key) => entries.get(key) ?? null,
            setItem: (key, value) => entries.set(key, value),
        },
    };
    try {
        assert.equal(new LocalStorageSettingsStore().load().ui_language, "ko");
        assert.equal(parseSettings({ ui_language: "unknown" }).ui_language, "ko");
        for (const language of locales) {
            new LocalStorageSettingsStore().save({ ...DEFAULT_SETTINGS, ui_language: language });
            assert.equal(new LocalStorageSettingsStore().load().ui_language, language);
        }
        assert.ok(DEVICE_KEYS.includes("ui_language"));
        assert.ok(!PREFERENCE_KEYS.includes("ui_language"));
    } finally {
        delete globalThis.window;
    }
});

test("settings still load when browser storage is blocked", async () => {
    const { DEFAULT_SETTINGS, LocalStorageSettingsStore } = await load("settings/webSettings.ts");
    globalThis.window = {
        get localStorage() { throw new DOMException("Blocked", "SecurityError"); },
    };
    try {
        const store = new LocalStorageSettingsStore();
        assert.deepEqual(store.load(), DEFAULT_SETTINGS);
        assert.doesNotThrow(() => store.save({ ...DEFAULT_SETTINGS, ui_language: "ja" }));
    } finally {
        delete globalThis.window;
    }
});

// Compare the visible title, dates, notices and every article in document order.
// The two source documents use one line per heading, paragraph or list item.
function koreanSourceBlocks(markdown) {
    return markdown.replace(/^# MDLogger /, "# ").split(/\r?\n/)
        .map(line => line.replace(/^(?:#{1,3} |> ?|- |\d+\. |---$)/, "")
            .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
            .replace(/\*\*|`/g, "")
            .trim())
        .filter(Boolean);
}

function renderedLegalBlocks(html) {
    return Array.from(html.matchAll(/<(h[123]|p|li)\b[^>]*>(.*?)<\/\1>/gs), match =>
        match[2].replace(/<[^>]*>/g, "").replaceAll("&amp;", "&").replaceAll("&#x27;", "'")
            .replaceAll("&quot;", '"').trim());
}

test("both signup documents render every article in the selected language", async () => {
    const { SettingsContext } = await load("settings/context.ts");
    const { DEFAULT_SETTINGS } = await load("settings/webSettings.ts");
    for (const [page, file, count, headings] of [
        ["Terms", "terms-of-service.md", 10, ["서비스 이용약관", "Terms of Service", "サービス利用規約"]],
        ["PrivacyPolicy", "privacy-policy.md", 13, ["개인정보 처리방침", "Privacy Policy", "プライバシーポリシー"]],
    ]) {
        const source = await readFile(new URL(`../../docs/${file}`, import.meta.url), "utf8");
        const component = (await load(`routes/${page}Page.tsx`))[`${page}Page`];
        for (const [index, language] of locales.entries()) {
            const html = renderToStaticMarkup(createElement(StaticRouter, { location: "/" },
                createElement(SettingsContext.Provider, { value: { settings: { ...DEFAULT_SETTINGS, ui_language: language } } },
                    createElement(component),
                ),
            ));
            assert.match(html, new RegExp(`class="legal-page" lang="${language}"`));
            assert.match(html, new RegExp(`<h1[^>]*>${headings[index]}</h1>`));
            assert.equal((html.match(/<h2>/g) ?? []).length, count);
            assert.match(html, /withdrawn_at/);
            assert.match(html, /Flatpak/);
            assert.doesNotMatch(html, /지원 종료|end of support|サポート終了/i);
            if (language === "ko") {
                assert.deepEqual(renderedLegalBlocks(html), koreanSourceBlocks(source), file);
            } else {
                assert.match(html, language === "en" ? /Official distribution of the Linux desktop app/ : /Linux版デスクトップアプリの公式配布について/);
                if (page === "Terms") {
                    assert.match(html, language === "en" ? /Export Portable Archive.*Import Portable Archive/s : /ポータブルアーカイブをエクスポート.*ポータブルアーカイブをインポート/s);
                } else {
                    assert.match(html, language === "en" ? /\.mdlogger-export.*without encryption/s : /\.mdlogger-export.*暗号化されずに/s);
                }
                const withoutNamesMarkedKorean = html.replace(/<span lang="ko">[^<]*<\/span>/g, "");
                assert.ok(!/\p{Script=Hangul}/u.test(withoutNamesMarkedKorean), `${page}: untranslated Korean in ${language}`);
            }
        }
    }
});
