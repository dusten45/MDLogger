import { activeThemes, fetchDecks } from "../decks/deckCatalog";
import type { Analysis } from "./analytics";
import { getHistoryPage, getPersonalAnalysis, getRecordState } from "./gameApi";
import { listGameModes } from "./modes";
import type { GameMode } from "./types";

const CATALOG_TTL = 60_000;
const MAX_ANALYSES = 12;
type Freshness = "shared" | "fresh";

// Only reference lists have a freshness window. Never skip online game reads
// or the epoch checks in gameApi on the strength of a cached list.
function catalog<T>(load: () => Promise<T[]>) {
    let rows: T[] | undefined;
    let expires = 0;
    let pending: Promise<T[]> | undefined;
    function peek() {
        return Date.now() < expires ? rows : undefined;
    }
    function read(refresh = false) {
        if (pending && !refresh) return pending;
        const cached = peek();
        if (!refresh && cached) return Promise.resolve(cached);
        const request = load().then(result => {
            if (pending === request) {
                rows = result;
                expires = Date.now() + CATALOG_TTL;
            }
            return result;
        }).finally(() => {
            if (pending === request) pending = undefined;
        });
        pending = request;
        return request;
    }
    return { read, peek, available: () => Boolean(pending || peek()) };
}

// Created inside RecordScope, whose key changes even on a new login by the
// same user. No account data or tokens are persisted in browser storage.
export class SessionQueries {
    private readonly all = catalog(() => listGameModes({ includeInactive: true }));
    private readonly active = catalog(() => listGameModes());
    readonly decks;
    private readonly pending = new Map<string, Promise<unknown>>();
    private readonly analyses = new Map<string, Analysis>();
    private readonly listeners = new Set<() => void>();
    private revision = 0;
    private snapshot = 0;

    constructor(
        private readonly isCurrent: () => boolean,
        private readonly fetchAnalysis = getPersonalAnalysis,
    ) {
        this.decks = catalog(() => fetchDecks(isCurrent));
    }

    modes(includeInactive = false, refresh = false): Promise<GameMode[]> {
        if (includeInactive) return this.all.read(refresh);
        if (this.all.available()) {
            return this.all.read(refresh).then(rows => rows.filter(row => row.is_active));
        }
        return this.active.read(refresh);
    }

    cachedModes(includeInactive = false) {
        const modes = this.all.peek();
        return includeInactive ? modes : modes?.filter(row => row.is_active) ?? this.active.peek();
    }

    cachedDecks() {
        // The bundled catalog and the last verified extension are both usable
        // while a newer, backwards-compatible extension is being checked.
        return this.decks.peek() ?? [...activeThemes()];
    }

    private share<T>(
        key: string, load: () => Promise<T>, freshness: Freshness,
        onCurrent?: (value: T) => void,
    ): Promise<T> {
        const existing = this.pending.get(key);
        if (existing && freshness === "shared") return existing as Promise<T>;
        const request: Promise<T> = load().then(value => {
            // A new read, a write or a login can supersede an in-flight response.
            if (!this.isCurrent() || this.pending.get(key) !== request) throw new Error("Stale game data");
            onCurrent?.(value);
            return value;
        }).finally(() => {
            if (this.pending.get(key) === request) this.pending.delete(key);
        });
        this.pending.set(key, request);
        return request;
    }

    // Explicit refresh and undo must never join a pre-write request.
    record(date: string, freshness: Freshness = "shared") {
        return this.share("record:" + date, () => getRecordState(date), freshness);
    }

    history(context: string | null, freshness: Freshness = "shared") {
        return this.share(JSON.stringify(["history", context]), () => getHistoryPage(context), freshness);
    }

    cachedAnalysis(view: Analysis["view"], mode: string | null, compare: string | null) {
        return this.isCurrent() ? this.analyses.get(JSON.stringify([view, mode, compare])) : undefined;
    }

    analysis(view: Analysis["view"], mode: string | null, compare: string | null, freshness: Freshness = "shared") {
        const key = JSON.stringify([view, mode, compare]);
        return this.share(key, () => this.fetchAnalysis(view, mode, compare), freshness, data => {
            if (data.snapshot_version < this.snapshot) {
                throw new Error("Stale analysis");
            }
            if (data.snapshot_version > this.snapshot) {
                this.snapshot = data.snapshot_version;
                this.analyses.clear();
            }
            this.analyses.delete(key);
            this.analyses.set(key, data);
            if (this.analyses.size > MAX_ANALYSES) {
                this.analyses.delete(this.analyses.keys().next().value!);
            }
        });
    }

    subscribe = (listener: () => void) => {
        this.listeners.add(listener);
        return () => { this.listeners.delete(listener); };
    };

    getRevision = () => this.revision;

    // A write can finish after navigation. Refresh whichever page is mounted.
    invalidate = () => {
        this.revision++;
        this.analyses.clear();
        this.pending.clear();
        for (const listener of this.listeners) {
            try {
                listener();
            } catch (error) {
                // A render failure cannot undo a server receipt or block other views.
                console.error("Game refresh notification failed", error);
            }
        }
    };
}
