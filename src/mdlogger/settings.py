"""프로필별 기본 모드 설정을 읽고 쓴다."""

from __future__ import annotations

import re
from typing import Protocol

from .models import GameMode

# default_mode 특수값: 직전 사용 모드를 따름 (spec §3.1).
DEFAULT_MODE_LAST_USED = "last_used"
_MONTHLY_MODE = re.compile(r"(rank|rating)-[0-9]{4}-(?:0[1-9]|1[0-2])")


def resolve_preferred_mode(
    preferred_id: str | None, active_ids: list[str]
) -> str | None:
    """설정 화면과 기록 화면에서 동일한 월간 시즌을 가리킨다."""
    if not preferred_id or preferred_id == DEFAULT_MODE_LAST_USED:
        return None
    monthly = _MONTHLY_MODE.fullmatch(preferred_id)
    if monthly:
        return max(
            (
                mode_id
                for mode_id in active_ids
                if mode_id >= preferred_id
                and mode_id.startswith(f"{monthly[1]}-")
                and _MONTHLY_MODE.fullmatch(mode_id)
            ),
            default=None,
        )
    return preferred_id if preferred_id in active_ids else None


class _ModeStore(Protocol):
    def active_modes(self) -> list[GameMode]: ...

    def get_default_mode(self) -> str | None: ...

    def set_default_mode(self, mode_id: str | None) -> None: ...


class ModeSettings:
    """기본 모드 설정 접근 헬퍼 (GameService 또는 repository 주입)."""

    def __init__(self, store: _ModeStore):
        self._store = store

    def active_modes(self) -> list[GameMode]:
        return self._store.active_modes()

    @property
    def default_mode(self) -> str | None:
        return self._store.get_default_mode()

    def set_default_mode(self, mode_id: str | None) -> None:
        self._store.set_default_mode(mode_id)
