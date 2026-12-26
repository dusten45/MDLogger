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

test("new and edited drafts keep user input when the underlying game changes", async () => {
    const { rebaseDraft, changedEditFields } = await load("games/formModel.ts");
    const previous = { scoreBase: 1000, ratingBase: null, rankBefore: null, rankAfter: null, note: "", turns: 1 };
    const draft = { ...previous, note: "메모", scoreDelta: "120" };
    assert.equal(rebaseDraft(draft, previous, { ...previous }), null);
    assert.deepEqual(rebaseDraft(draft, previous, { ...previous, scoreBase: 800 }), { ...draft, scoreBase: 800 });
    const changes = changedEditFields(previous, { turns: 1, note: draft.note });
    assert.deepEqual({ ...previous, turns: 9, ...changes }, { ...previous, turns: 9, note: "메모" });
});

test("a memo edit preserves missing points without allowing existing scores to be cleared", async () => {
    const { buildGamePayload, gameToFormState } = await load("games/formModel.ts");
    const mode = { standing_kind: "event_points", play_context_id: "wcq_2026" };
    const game = {
        ...mode, played_at: "2026-12-01T12:00:00", result: "win", turns: null, my_deck: "낙인", opp_deck: "야미",
        event_points_before: null, event_points_after: 120,
    };
    const form = gameToFormState(game, mode, { memo_enabled: true, score_input_mode: "delta" });
    const { payload } = buildGamePayload({ ...form, note: "메모" });
    assert.equal(payload.event_points_before, null);
    assert.equal(payload.turns, null);
    assert.ok(buildGamePayload({ ...form, scoreAfter: "" }).error);
});

test("analysis requests share work but cannot outlive a write, refresh or login", async () => {
    const { SessionQueries } = await load("games/sessionQueries.ts");
    let current = true;
    let request = Promise.withResolvers();
    const queries = new SessionQueries(() => current, () => request.promise);
    const fetch = () => queries.analysis("decks", null, null);
    const cached = () => queries.cachedAnalysis("decks", null, null);
    const result = { view: "decks", mode_id: null, snapshot_version: 2, pairs: [] };
    const previous = fetch();
    assert.equal(fetch(), previous);
    queries.invalidate();
    const old = request;
    request = Promise.withResolvers();
    request.resolve(result);
    assert.equal(await fetch(), result);
    old.resolve(result);
    await assert.rejects(previous);
    assert.equal(cached(), result);
    request = Promise.withResolvers();
    const superseded = fetch();
    const firstRead = request;
    request = Promise.withResolvers();
    const refreshed = queries.analysis("decks", null, null, "fresh");
    request.resolve(result);
    assert.equal(await refreshed, result);
    firstRead.resolve({ ...result, snapshot_version: 3 });
    await assert.rejects(superseded);
    assert.equal(cached(), result);
    const pending = fetch();
    current = false;
    await assert.rejects(pending);
    assert.equal(cached(), undefined);
});

test("both sides of the matchup use the same sample", () => {
    const filter = analysis.indexPairs(cases.pairs, bundledThemes);
    for (const [deck,match,other,op,n,w] of cases.filters) {
        const result = filter({deck,match},{deck:other,match:op},"");
        for (const { deck, summary } of result.mine) {
            assert.equal(result.opponentsFor(deck).reduce((sum, row) => sum + row.summary.games, 0), summary.games);
        }
        assert.equal(result.opponentsFor(""), result.opponent);
        for (const rows of [result.mine,result.opponent]) {
            assert.equal(rows.reduce((x,r) => x+r.summary.games,0),n);
            assert.equal(rows.reduce((x,r) => x+r.summary.wins,0),w);
        }
    }
});
