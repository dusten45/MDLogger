// 시작 시 기본 모드 결정 + 마지막 사용 모드 기억 (데스크톱 `db.py`의
// resolve_default_mode_id와 동일한 의미, spec §1.1).
//
// 웹은 프로필 DB가 없으므로 `last_used_mode`를 localStorage에 둔다(동기화 대상
// 아님). `default_mode`는 설정(localStorage, 취향 설정)에서 온다.

import type { GameMode } from "./types";

const LAST_USED_KEY = "mdlogger.last_used_mode";
const MONTHLY_MODE_ID = /^(rank|rating)-(\d{4})-(0[1-9]|1[0-2])$/;

export function getLastUsedModeId(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.localStorage.getItem(LAST_USED_KEY);
  } catch {
    return null;
  }
}

export function setLastUsedModeId(modeId: string): void {
  if (typeof window === "undefined") {
    return;
  }
  try {
    window.localStorage.setItem(LAST_USED_KEY, modeId);
  } catch {
    // 선택적 취향 저장 실패는 이미 확인된 경기 저장 성공을 바꾸지 않는다.
  }
}

export function resolvePreferredModeId(preferredId: string | null, activeModes: GameMode[]): string | null {
  const monthlyKind = preferredId && MONTHLY_MODE_ID.exec(preferredId)?.[1];
  if (preferredId && monthlyKind) {
    let newestId: string | null = null;
    for (const { id } of activeModes) {
      if (id >= preferredId && (newestId === null || id > newestId) && MONTHLY_MODE_ID.exec(id)?.[1] === monthlyKind) {
        newestId = id;
      }
    }
    return newestId;
  }
  return activeModes.find((mode) => mode.id === preferredId)?.id ?? null;
}

/**
 * 시작 시 사용할 모드 id를 결정한다.
 * - 설정에 지정된 모드, 마지막으로 사용한 모드 순서로 시도한다.
 * - 월간 모드는 같은 종류의 활성 모드 중 가장 최근 시즌으로 이동한다.
 * - 선택할 수 있는 모드가 없으면 첫 활성 모드
 * - 활성 모드가 없으면 null
 */
export function resolveInitialModeId(
  modes: GameMode[],
  defaultMode: string,
  lastUsedModeId: string | null,
): string | null {
  const activeModes = modes.filter((mode) => mode.is_active);
  if (defaultMode && defaultMode !== "last_used") {
    const resolvedId = resolvePreferredModeId(defaultMode, activeModes);
    if (resolvedId !== null) {
      return resolvedId;
    }
  }
  return resolvePreferredModeId(lastUsedModeId, activeModes) ?? activeModes[0]?.id ?? null;
}
