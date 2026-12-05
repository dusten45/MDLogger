import assert from "node:assert/strict";
import { test } from "node:test";
import { resolveInitialModeId } from "../src/games/modeSelection.ts";

const mode = (id, is_active = true) => ({ id, is_active });

test("remembered ranked and rating modes advance during rollover overlap", () => {
    const modes = [
        mode("rank-2026-12"), mode("rating-2026-12"),
        mode("rank-2027-01"), mode("rating-2027-01"),
    ];
    assert.equal(resolveInitialModeId(modes, "last_used", "rank-2026-12"), "rank-2027-01");
    assert.equal(resolveInitialModeId(modes, "last_used", "rating-2026-12"), "rating-2027-01");
});

test("configured and remembered rating modes stay on rating after deactivation", () => {
    const modes = [mode("rank-2027-01"), mode("rating-2027-01"), mode("rating-2026-12", false)];
    assert.equal(resolveInitialModeId(modes, "rating-2026-12", "rank-2027-01"), "rating-2027-01");
    assert.equal(resolveInitialModeId(modes, "last_used", "rating-2026-12"), "rating-2027-01");
    assert.equal(resolveInitialModeId(modes.slice(0, 2), "rating-2026-12", null), "rating-2027-01");
});

test("monthly selection uses the newest active season at or after the preferred month", () => {
    const modes = [
        mode("rank-2027-02"), mode("rating-2027-03"), mode("rating-2027-04", false),
        mode("rating-2027-02"), mode("rating-2027-13"),
    ];
    assert.equal(resolveInitialModeId(modes, "", "rating-2027-01"), "rating-2027-03");
    assert.equal(resolveInitialModeId(modes, "rating-2027-03", null), "rating-2027-03");
    assert.equal(resolveInitialModeId(modes, "rating-2027-04", null), "rank-2027-02");
});

test("non-monthly selection keeps an active event and falls back after deactivation", () => {
    const event = "dc-cup-2026-10";
    const modes = [mode("rank-2027-01"), mode("rating-2027-01"), mode(event)];
    assert.equal(resolveInitialModeId(modes, event, "rating-2027-01"), event);
    assert.equal(resolveInitialModeId(modes, "last_used", event), event);
    const inactiveModes = [...modes.slice(0, 2), mode(event, false), mode("dc-cup-2027-01")];
    assert.equal(resolveInitialModeId(inactiveModes, event, "rating-2027-01"), "rating-2027-01");
    assert.equal(resolveInitialModeId(inactiveModes, "last_used", event), "rank-2027-01");
});

test("unavailable defaults try the last-used event or monthly season before the first active mode", () => {
    const endedEvent = "dc-cup-2026-10";
    const activeEvent = "dc-cup-2027-01";
    const modes = [mode("rank-2027-01"), mode("rating-2027-01"), mode(endedEvent, false), mode(activeEvent)];
    for (const defaultMode of [endedEvent, "rating-2027-02"]) {
        assert.equal(resolveInitialModeId(modes, defaultMode, activeEvent), activeEvent);
        assert.equal(resolveInitialModeId(modes, defaultMode, "rating-2026-12"), "rating-2027-01");
    }
});

test("selection uses the first active mode or null without active modes", () => {
    const modes = [mode("rank-2026-12", false), mode("rank-2027-01")];
    assert.equal(resolveInitialModeId(modes, "last_used", null), "rank-2027-01");
    assert.equal(resolveInitialModeId([modes[0]], "last_used", null), null);
    assert.equal(resolveInitialModeId([], "last_used", null), null);
});
