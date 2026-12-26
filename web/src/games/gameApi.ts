// 경기 읽기/쓰기 클라이언트 (spec §3.1, §3.2).
// 쓰기는 `apply_game_changes` 단일 change + 낙관적 동시성(expected_change_version).

import { CLIENT_VERSION } from "../lib/build";
import { getSupabaseClient } from "../lib/supabase";
import type { Analysis, Season, Summary } from "./analytics";
import type { Game, GamePayload } from "./types";

const SYNC_SCHEMA_VERSION = 1;
const GAME_EPOCH = "themes-1";

async function requireGameEpoch(): Promise<void> {
  const { data, error } = await getSupabaseClient().rpc("get_game_epoch");
  if (error) throw error;
  if (data !== GAME_EPOCH) throw new Error("서버 경기 데이터 전환을 기다리고 있습니다.");
}
const PAYLOAD_VERSION = 2;

export interface ChangeResult {
  id: string;
  status: "applied" | "conflict";
  change_version?: number;
  expected_change_version?: number | null;
  current_change_version?: number | null;
  remote?: Game | null;
}

interface ApplyResponse {
  results: ChangeResult[];
}

export interface CreateResult {
  id: string;
  change_version: number;
}

export interface CreateAttempt {
  readonly id: string;
  readonly request_id: string;
  readonly payload: Readonly<GamePayload>;
}

export interface RecordState {
  snapshot_version: number;
  today: { wins: number; losses: number };
  last_game: Game | null;
  last_my_deck: string | null;
  latest_by_mode: Game[];
}

export interface HistoryCursor { played_at: string; id: string }
export interface HistoryPageResult {
  games: Game[];
  snapshot_version: number;
  has_more: boolean;
  next_cursor: HistoryCursor | null;
  stale: boolean;
}

export class GameMutationRejectedError extends Error {
  constructor(public readonly code: string, public readonly status?: number) {
    super("Game mutation rejected.");
    this.name = "GameMutationRejectedError";
  }
}

export class GameConflictError extends Error {
  readonly code = "game_conflict";

  constructor(public readonly result: ChangeResult) {
    super("Game mutation conflict.");
    this.name = "GameConflictError";
  }
}

class GameMutationUnconfirmedError extends Error {
  readonly code = "game_mutation_unconfirmed";

  constructor() {
    super("Game mutation was not confirmed.");
    this.name = "GameMutationUnconfirmedError";
  }
}

async function applyChanges(changes: unknown[]): Promise<ChangeResult> {
  const { data, error, status } = await getSupabaseClient().rpc("apply_game_changes", {
    p_epoch: GAME_EPOCH,
    sync_schema_version: SYNC_SCHEMA_VERSION,
    payload_version: PAYLOAD_VERSION,
    changes,
  });
  if (error) {
    const code = error.code ?? "";
    if (/^(22|23|28|42501)/.test(code)) {
      throw new GameMutationRejectedError(code, status);
    }
    throw { ...error, status };
  }
  const results = (data as ApplyResponse | null)?.results;
  if (!Array.isArray(results) || results.length !== 1) throw new GameMutationUnconfirmedError();
  const result = results[0];
  if (!result || !["applied", "conflict"].includes(result.status)
    || result.id !== (changes[0] as { id: string }).id) {
    throw new GameMutationUnconfirmedError();
  }
  return result;
}

export function prepareCreate(payload: GamePayload): CreateAttempt {
  return Object.freeze({
    id: generateId(), request_id: generateId(), payload: Object.freeze({ ...payload }),
  });
}

function receipt(result: ChangeResult): CreateResult {
  if (!Number.isSafeInteger(result.change_version) || (result.change_version ?? 0) <= 0) {
    throw new GameMutationUnconfirmedError();
  }
  return { id: result.id, change_version: result.change_version! };
}

export async function createGame(attempt: CreateAttempt): Promise<CreateResult> {
  const result = await applyChanges([
    { op: "create", ...attempt, client_version: CLIENT_VERSION },
  ]);
  if (result.status === "conflict") {
    throw new GameConflictError(result);
  }
  return receipt(result);
}

export async function updateGame(
  id: string,
  expectedChangeVersion: number,
  payload: Partial<GamePayload>,
): Promise<CreateResult> {
  const result = await applyChanges([
    {
      op: "update",
      id,
      expected_change_version: expectedChangeVersion,
      client_version: CLIENT_VERSION,
      payload,
    },
  ]);
  if (result.status === "conflict") {
    throw new GameConflictError(result);
  }
  return receipt(result);
}

export async function deleteGame(
  id: string,
  expectedChangeVersion: number,
): Promise<void> {
  // The server treats a missing version as an unconditional offline delete.
  // History always acts on a specific version the user has seen.
  if (!Number.isSafeInteger(expectedChangeVersion) || expectedChangeVersion < 1) {
    throw new GameMutationRejectedError("invalid_change_version");
  }
  const result = await applyChanges([{ op: "delete", id, expected_change_version: expectedChangeVersion }]);
  if (result.status === "conflict") {
    throw new GameConflictError(result);
  }
  receipt(result);
}

export async function undoLatestGame(game: CreateResult): Promise<boolean> {
  const { data, error } = await getSupabaseClient().rpc("undo_latest_game", {
    p_id: game.id, p_change_version: game.change_version, p_epoch: GAME_EPOCH,
  });
  if (error) throw error;
  if (typeof data !== "boolean") throw new GameMutationUnconfirmedError();
  return data;
}

export async function getRecordState(localDate: string): Promise<RecordState> {
  await requireGameEpoch();
  const { data, error } = await getSupabaseClient().rpc("get_record_state", { p_local_date: localDate });
  if (error) throw error;
  if (!data || !Array.isArray(data.latest_by_mode) || !data.today) throw new Error("기록 상태를 확인할 수 없습니다.");
  return data as RecordState;
}

const count = (value: unknown): value is number => Number.isSafeInteger(value) && Number(value) >= 0;

function validSummary(value: Summary, outcomes: string) {
  return value && [value.games, value.wins, value.first_games, value.first_wins, value.second_games,
    value.second_wins, value.turns_sum, value.turns_count].every(count)
    && value.first_games + value.second_games <= value.games
    && value.first_wins <= value.first_games && value.second_wins <= value.second_games
    && value.first_wins + value.second_wins <= value.wins
    && value.turns_count <= value.games && typeof outcomes === "string"
    && /^[WL]*$/.test(outcomes) && outcomes.length === value.games
    && outcomes.replace(/L/g, "").length === value.wins;
}

function validSeason(season: Season | undefined, id: string | null) {
  return season && season.mode_id === id && validSummary(season.summary, season.outcomes)
    && [season.top_my, season.top_opp].every(rows => Array.isArray(rows)
      && rows.every(row => row && typeof row.deck === "string" && count(row.games) && row.games > 0));
}

const RECENT_LIMIT = 100; // RPC contract, independent of the picker.

export function readAnalysis(value: unknown, view: Analysis["view"], mode: string | null, compare: string | null): Analysis {
  const data = value as Analysis;
  if (data?.view === view && data.mode_id === mode && count(data.snapshot_version)) {
    switch (data.view) {
      case "overview":
        if (validSummary(data.summary, data.outcomes) && Array.isArray(data.recent_rows)
            && data.recent_rows.length === Math.min(RECENT_LIMIT, data.summary.games)
            && data.recent_rows.every(row => row && ["win", "lose"].includes(row.result)
              && [null, "first", "second"].includes(row.turn_order)
              && (row.turns === null || Number.isSafeInteger(row.turns)))
            && data.outcomes.endsWith(data.recent_rows.map(row => row.result === "win" ? "W" : "L").join(""))
            && Array.isArray(data.series) && (mode || !data.series.length)
            && data.series.every(p => p && typeof p.played_at === "string" &&
              (p.standing_kind === "rank" ? typeof p.tier === "string" && count(p.division)
              : ["rating", "event_points"].includes(p.standing_kind) && Number.isFinite(p.value)))) return data;
        break;
      case "decks":
        if (Array.isArray(data.pairs) && data.pairs.every(row => row && count(row.wins)
            && count(row.games) && row.games > 0 && row.wins <= row.games
            && typeof row.my_deck === "string" && typeof row.opp_deck === "string"
            && [null, "first", "second"].includes(row.turn_order))) return data;
        break;
      case "seasons":
        if (Array.isArray(data.available) && data.available.every(m => m && typeof m.id === "string"
            && typeof m.display_name === "string" && typeof m.play_context_id === "string"
            && m.play_context_id && ["rank", "rating", "event_points"].includes(m.standing_kind)
            && count(m.games) && (m.last_played_at === null || typeof m.last_played_at === "string"))
            && (mode === null && compare === null ? !data.a && !data.b
              : validSeason(data.a, mode) && validSeason(data.b, compare))) return data;
    }
  }
  throw new Error("통계를 확인할 수 없습니다.");
}

export async function getPersonalAnalysis(view: Analysis["view"], mode: string | null, compare: string | null): Promise<Analysis> {
  const { data, error } = await getSupabaseClient().rpc("get_personal_analysis", {
    p_view: view, p_mode_id: mode, p_compare_mode_id: compare,
  });
  if (error) throw error;
  return readAnalysis(data, view, mode, compare);
}

export async function getHistoryPage(context: string | null, cursor: HistoryCursor | null = null,
  snapshotVersion: number | null = null): Promise<HistoryPageResult> {
  await requireGameEpoch();
  const { data, error } = await getSupabaseClient().rpc("list_game_history", {
    p_context: context, p_before_played_at: cursor?.played_at ?? null,
    p_before_id: cursor?.id ?? null, p_limit: 100, p_snapshot_version: snapshotVersion,
  });
  if (error) throw error;
  if (!data || !Array.isArray(data.games) || typeof data.stale !== "boolean") throw new Error("기록 목록을 확인할 수 없습니다.");
  return data as HistoryPageResult;
}

function generateId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  // 구형/테스트 환경 폴백.
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
    const random = (Math.random() * 16) | 0;
    const value = char === "x" ? random : (random & 0x3) | 0x8;
    return value.toString(16);
  });
}
