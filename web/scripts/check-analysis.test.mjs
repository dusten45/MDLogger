import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { after, test } from "node:test";
import { createServer } from "vite";

const vite = await createServer({
    configFile: false, envDir: false, cacheDir: process.env.MDLOGGER_OFFLINE_RUN,
    optimizeDeps: { noDiscovery: true, include: [] },
    server: { middlewareMode: true, watch: null, hmr: false, ws: false },
});
after(() => vite.close());

const load = name => vite.ssrLoadModule("/src/" + name);
const read = async path => JSON.parse(await readFile(new URL("../../" + path, import.meta.url), "utf8"));
const cases = await read("tests/analysis_cases.json");
const analysis = await load("games/analytics.ts");
const { readAnalysis } = await load("games/gameApi.ts");
const { readCatalog } = await load("decks/deckCatalog.ts");
const { bundledThemes, parseDeck, serializeDeck, byCodePoint, catalogOverlaps } = await load("decks/deckSelection.ts");
const { formatDeckName } = await load("i18n/deckTranslations.ts");

test("approved themes round trip without aliases, ambiguity or UTF-16 ordering", async () => {
    assert.deepEqual(bundledThemes, await read("src/mdlogger/data/decks.json"));
    assert.deepEqual(catalogOverlaps(bundledThemes), []);
    assert.deepEqual(parseDeck("가 나", ["가", "나", "가 나"]), []);
    assert.equal(serializeDeck(["𐀀", "가"]), "가 𐀀");
    for (const [keys, text] of cases.decks) {
        assert.equal(serializeDeck(keys), text);
        assert.deepEqual(parseDeck(text), [...new Set(keys)].sort(byCodePoint));
    }
    for (const invalid of ["낙인 낙인", "드래곤테일 낙인", "낙인  야미", "Branded"]) assert.deepEqual(parseDeck(invalid), []);
    assert.equal(formatDeckName("낙인 드래곤테일", "en"), "Branded Dracotail");
    assert.equal(formatDeckName("낙인 드래곤테일", "ja"), "烙印 ドラゴンテイル");
    const next = readCatalog({ catalog: "themes-1", decks: [...bundledThemes,"추가"] }, bundledThemes);
    assert.ok(next.includes("추가"));
    for (const data of [null, { decks: ["낙인드테"] }, { catalog:"themes-1", decks:bundledThemes }]) {
        assert.equal(readCatalog(data,next),next);
    }
});

test("ordered outcomes, Wilson limits, actual recent samples and changes", () => {
    const rows = [...cases.outcomes].map((result, index) => ({
        result: result === "W" ? "win" : "lose", turns: index < 2 ? 5 : 2, turn_order: index % 2 ? "second" : "first",
    }));
    const a = analysis.summarize(rows), b = analysis.summarize(rows.slice(-10));
    assert.deepEqual(analysis.fields.map(field => analysis.difference(a,b,field)),cases.deltas);
    assert.deepEqual(analysis.streaks(cases.outcomes),{previous:"W",length:3,longestWin:3,longestLoss:2});
    assert.deepEqual(analysis.rollingWins(cases.outcomes,10),[6,6,6]);
    assert.equal(analysis.rollingWins(cases.outcomes.slice(0,-1)+"L",10).at(-1),5);
    const removed = cases.outcomes.slice(0,8) + cases.outcomes.slice(9);
    assert.equal(analysis.rollingWins(removed,10).at(-1),7);
    assert.equal(analysis.streaks(removed).longestWin,4);
    for (const [w,n,label] of cases.intervals) assert.equal(analysis.interval(w,n),label);
    const overview = {view:"overview", mode_id:null,snapshot_version:2,summary:a,outcomes:cases.outcomes,recent_rows:rows,series:[]};
    assert.equal(readAnalysis(overview,"overview",null,null),overview);
    for (const broken of [{ outcomes:"L" }, { recent_rows:[] }, { mode_id:"missing" }]) {
        assert.throws(() => readAnalysis({...overview,...broken},"overview",null,null));
    }
});

test("both sides of the matchup use the same sample", () => {
    const filter = analysis.indexPairs(cases.pairs, bundledThemes);
    for (const [deck,match,other,op,n,w] of cases.filters) {
        const result = filter({deck,match},{deck:other,match:op},"");
        for (const rows of [result.mine,result.opponent]) {
            assert.equal(rows.reduce((x,r) => x+r.summary.games,0),n);
            assert.equal(rows.reduce((x,r) => x+r.summary.wins,0),w);
        }
    }
});
