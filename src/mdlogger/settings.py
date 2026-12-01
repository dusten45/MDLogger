"""프로필별 기본 모드 설정을 읽고 쓴다."""

from __future__ import annotations

from typing import Protocol

# default_mode 특수값: 직전 사용 모드를 따름 (spec §3.1).
DEFAULT_MODE_LAST_USED = "last_used"


class _ModeStore(Protocol):
    def get_default_mode(self) -> str | None: ...

    def set_default_mode(self, mode_id: str | None) -> None: ...


class ModeSettings:
    """기본 모드 설정 접근 헬퍼 (GameService 또는 repository 주입)."""

    def __init__(self, store: _ModeStore):
        self._store = store

    @property
    def default_mode(self) -> str | None:
        return self._store.get_default_mode()

    def set_default_mode(self, mode_id: str | None) -> None:
        self._store.set_default_mode(mode_id)
