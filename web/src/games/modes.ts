// 경기 모드 기준정보 조회 (서버 `game_modes` 원본, spec §3.1, B2).

import { getSupabaseClient } from "../lib/supabase";
import type { GameMode } from "./types";

export async function listGameModes({ includeInactive = false }: { includeInactive?: boolean } = {}): Promise<GameMode[]> {
  const query = getSupabaseClient().from("game_modes").select("*");
  const modes = includeInactive
    ? query.order("is_active", { ascending: false })
    : query.eq("is_active", true);
  const { data, error } = await modes
    .order("sort_order", { ascending: true })
    .order("id", { ascending: false });
  if (error) {
    throw error;
  }
  return (data ?? []) as GameMode[];
}
