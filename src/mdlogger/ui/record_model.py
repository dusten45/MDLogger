"""화면 주변의 기록만 읽는 프로필별 기록 관리 표 모델."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    Qt,
    Signal,
)

from ..game_service import GameService
from ..i18n import (
    deck_display_name,
    end_reason_label,
    mode_display_name,
    rank_tier_label,
    result_label,
    tr_text,
    turn_order_label,
)
from ..models import StandingKind

_PAGE_SIZE = 64
_MAX_PAGES = 4
_DISPLAY = Qt.ItemDataRole.DisplayRole
_TOOLTIP = Qt.ItemDataRole.ToolTipRole
_ALIGNMENT = Qt.ItemDataRole.TextAlignmentRole
_ID = Qt.ItemDataRole.UserRole


class RecordModel(QAbstractTableModel):
    read_failed = Signal()

    def __init__(self, games: GameService, parent):
        super().__init__(parent)
        self._games = games
        self._headers = [
            "ID",
            tr_text("시각"),
            tr_text("결과"),
            tr_text("모드"),
            tr_text("선/후공"),
            tr_text("내 덱"),
            tr_text("상대 덱"),
            tr_text("턴"),
            tr_text("종료"),
            tr_text("상태"),
            tr_text("메모"),
        ]
        self._mode_id: str | None = None
        self._themes: frozenset[str] = frozenset()
        self._mode_name_by_ctx: dict[str, str] = {}
        self._count = 0
        self._pages: dict[int, list[sqlite3.Row]] = {}
        self._failed = False

    def reload(
        self, mode_id: str | None, modes: list[sqlite3.Row], themes: frozenset[str]
    ) -> None:
        count = self._games.count_games(mode_id)
        self.beginResetModel()
        self._mode_id = mode_id
        self._themes = themes
        self._mode_name_by_ctx = {
            m["play_context_id"]: m["display_name"] for m in modes
        }
        self._pages.clear()
        self._count = count
        self._failed = False
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else self._count

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._headers)

    def headerData(self, section, orientation, role=_DISPLAY):
        if (
            role == _DISPLAY
            and orientation == Qt.Orientation.Horizontal
            and 0 <= section < len(self._headers)
        ):
            return self._headers[section]
        return None

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = _DISPLAY):
        if role == _ALIGNMENT:
            return (
                Qt.AlignmentFlag.AlignCenter
                if index.column() in (0, 2, 3, 4, 7, 8)
                else None
            )
        if role not in (_DISPLAY, _TOOLTIP, _ID) or not index.isValid() or self._failed:
            return None
        row = index.row()
        offset = row - row % _PAGE_SIZE
        if offset not in self._pages:
            try:
                page = self._games.get_record_page(self._mode_id, offset, _PAGE_SIZE)
            except (sqlite3.Error, ValueError):
                self._failed = True
                self.read_failed.emit()
                return None
            if len(self._pages) >= _MAX_PAGES:
                del self._pages[next(iter(self._pages))]
            self._pages[offset] = page
        page = self._pages[offset]
        if row - offset >= len(page):
            return None
        record = page[row - offset]
        if role == _ID:
            return record["id"] if index.column() == 0 else None
        return self._text(record, index.column())

    def update_record(self, row: int, record: sqlite3.Row) -> None:
        """An edit without a sort or filter change only repaints its own row."""
        offset = row - row % _PAGE_SIZE
        if offset in self._pages:
            self._pages[offset][row - offset] = record
        self.dataChanged.emit(
            self.index(row, 0), self.index(row, len(self._headers) - 1)
        )

    def _text(self, record: sqlite3.Row, column: int) -> str:
        match column:
            case 0:
                return str(record["id"])
            case 1:
                return record["played_at"] or ""
            case 2:
                return result_label(record["result"])
            case 3:
                return self._mode_badge(record)
            case 4:
                return turn_order_label(record["turn_order"])
            case 5 | 6:
                return deck_display_name(
                    record["my_deck" if column == 5 else "opp_deck"] or "",
                    themes=self._themes,
                )
            case 7:
                return str(record["turns"])
            case 8:
                return end_reason_label(record["end_reason"])
            case 9:
                return self._record_state(record)
            case _:
                return record["note"] or ""

    def _mode_badge(self, row) -> str:
        """기록 행의 모드 배지 (spec §6.5)."""
        name = self._mode_name_by_ctx.get(row["play_context_id"])
        if name is not None:
            return mode_display_name(name)
        kind = row["standing_kind"]
        if kind == StandingKind.RANK.value:
            return tr_text("랭크")
        if kind == StandingKind.RATING.value:
            return tr_text("레이팅")
        return tr_text("점수")

    def _record_state(self, row) -> str:
        """기록 행의 상태 변화 표시 (spec §6.5)."""
        kind = row["standing_kind"]
        if kind == StandingKind.RANK.value:
            before_tier = row["rank_tier_before"]
            before_div = row["rank_division_before"]
            after_tier = row["rank_tier_after"]
            after_div = row["rank_division_after"]
            if (
                before_tier
                and before_div is not None
                and after_tier
                and after_div is not None
            ):
                b = f"{rank_tier_label(before_tier)} {before_div}"
                a = f"{rank_tier_label(after_tier)} {after_div}"
                return f"{b} → {a}" if b != a else tr_text("{after} 유지", after=a)
            return tr_text("랭크")
        if kind == StandingKind.RATING.value:
            after = row["rating_after"]
            return (
                tr_text("레이팅 {rating}", rating=after)
                if after is not None
                else tr_text("레이팅")
            )
        after = row["event_points_after"]
        before = row["event_points_before"]
        if after is None:
            return tr_text("점수")
        if before is not None:
            return f"{after} ({after - before:+,})"
        return str(after)
