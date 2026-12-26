"""게임 기록용 repository 및 계정 범위 서비스 경계."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Literal, Protocol, overload

from . import analytics as a
from . import db
from .models import GameMode, RankStanding, RecordBase, RecordBaseChanged, StandingKind
from .paths import DB_PATH, copy_database_via_backup
from .profiles import ProfileKind


class GameRepository(Protocol):
    """현재 프로필의 게임 기록 저장소 계약."""

    def close(self) -> None: ...

    def backup_to(self, destination: Path) -> None: ...

    def insert_game(self, data: dict, *, expected: RecordBase | None = None) -> int: ...

    def update_game(self, original: sqlite3.Row, data: dict) -> bool: ...

    def delete_game(self, original: sqlite3.Row, *, latest: bool = False) -> bool: ...

    def get_game(self, game_id: int) -> sqlite3.Row | None: ...

    def get_last_game(self) -> sqlite3.Row | None: ...

    def last_value(self, mode: GameMode) -> RankStanding | int | None: ...

    def get_last_my_deck(self) -> str: ...

    def get_today_record(self) -> tuple[int, int]: ...

    def count_games(self, mode_id: str | None = None) -> int: ...

    def revision(self) -> tuple[int, int]: ...

    def get_record_page(
        self, mode_id: str | None, offset: int, limit: int
    ) -> list[sqlite3.Row]: ...

    def get_all_games(self) -> list[sqlite3.Row]: ...

    def get_analysis(
        self, view: str, mode_id: str | None = None, compare_mode_id: str | None = None
    ) -> a.Analysis: ...

    def get_play_modes(self) -> list[sqlite3.Row]: ...

    def get_active_play_modes(self) -> list[sqlite3.Row]: ...

    def get_default_mode(self) -> str | None: ...

    def set_default_mode(self, mode_id: str | None) -> None: ...

    def set_last_used_mode(self, mode_id: str | None) -> None: ...

    def resolve_default_mode_id(self, active_ids: list[str]) -> str | None: ...


class SqliteGameRepository:
    """기존 ``db.py`` 쿼리를 하나의 SQLite 연결에 결합한다."""

    def __init__(self, connection: sqlite3.Connection):
        self._connection = connection

    @classmethod
    def open(cls, db_path: Path | str = DB_PATH) -> SqliteGameRepository:
        connection = db.connect(db_path)
        try:
            db.init_db(connection)
        except Exception:
            connection.close()
            raise
        return cls(connection)

    def close(self) -> None:
        self._connection.close()

    def backup_to(self, destination: Path) -> None:
        copy_database_via_backup(self._connection, destination)

    def insert_game(self, data: dict, *, expected: RecordBase | None = None) -> int:
        return db.insert_game(self._connection, data, expected=expected)

    def update_game(self, original: sqlite3.Row, data: dict) -> bool:
        return db.update_game(self._connection, original["id"], data, expected=original)

    def delete_game(self, original: sqlite3.Row, *, latest: bool = False) -> bool:
        return db.delete_game(
            self._connection, original["id"], expected=original, latest=latest
        )

    def get_game(self, game_id: int) -> sqlite3.Row | None:
        return db.get_game(self._connection, game_id)

    def get_last_game(self) -> sqlite3.Row | None:
        return db.get_last_game(self._connection)

    def last_value(self, mode: GameMode) -> RankStanding | int | None:
        return db.last_value(self._connection, mode)

    def get_last_my_deck(self) -> str:
        return db.get_last_my_deck(self._connection)

    def get_today_record(self) -> tuple[int, int]:
        return db.get_today_record(self._connection)

    def count_games(self, mode_id: str | None = None) -> int:
        return db.count_games(self._connection, mode_id)

    def revision(self) -> tuple[int, int]:
        # total_changes covers this connection. data_version covers commits from
        # other connections, including the sync worker and portable imports.
        external = self._connection.execute("PRAGMA data_version").fetchone()[0]
        return self._connection.total_changes, external

    def get_record_page(
        self, mode_id: str | None, offset: int, limit: int
    ) -> list[sqlite3.Row]:
        return db.get_record_page(self._connection, mode_id, offset, limit)

    def get_all_games(self) -> list[sqlite3.Row]:
        return db.get_all_games(self._connection)

    def get_analysis(
        self, view: str, mode_id: str | None = None, compare_mode_id: str | None = None
    ) -> a.Analysis:
        return db.get_analysis(self._connection, view, mode_id, compare_mode_id)

    def get_play_modes(self) -> list[sqlite3.Row]:
        return db.get_play_modes(self._connection)

    def get_active_play_modes(self) -> list[sqlite3.Row]:
        return db.get_active_play_modes(self._connection)

    def get_default_mode(self) -> str | None:
        return db.get_default_mode(self._connection)

    def set_default_mode(self, mode_id: str | None) -> None:
        db.set_default_mode(self._connection, mode_id)

    def set_last_used_mode(self, mode_id: str | None) -> None:
        db.set_last_used_mode(self._connection, mode_id)

    def resolve_default_mode_id(self, active_ids: list[str]) -> str | None:
        return db.resolve_default_mode_id(self._connection, active_ids)


@dataclass(frozen=True, slots=True)
class GameHeader:
    today: tuple[int, int]
    count: int
    standings: list[tuple[GameMode, RankStanding | int | None]]


class SaveResult(Enum):
    SAVED = auto()
    SAVED_WITHOUT_LAST_MODE = auto()
    CONFLICT = auto()
    RETRY = auto()
    MODE_UNAVAILABLE = auto()
    READ_FAILED = auto()
    CANCELLED = auto()


class GameService:
    """UI가 공유하는 현재 프로필 범위의 게임 기능 진입점."""

    def __init__(self, repository: GameRepository):
        self._repository = repository

    @classmethod
    def open(cls, db_path: Path | str = DB_PATH) -> GameService:
        return cls(SqliteGameRepository.open(db_path))

    def close(self) -> None:
        self._repository.close()

    def backup_to(self, destination: Path) -> None:
        self._repository.backup_to(destination)

    def record_game(self, base: RecordBase, data: dict) -> SaveResult | RecordBase:
        """기준이 달라지면 새 기준을 돌려준다. 커밋 후에는 재생성을 요청하지 않는다."""
        try:
            self._repository.insert_game(data, expected=base)
        except RecordBaseChanged as change:
            return change.current or SaveResult.MODE_UNAVAILABLE
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Failed to record a game")
            return SaveResult.RETRY
        try:
            self._repository.set_last_used_mode(base.mode.id)
        except (sqlite3.Error, OSError):
            logging.exception("Failed to remember the mode after recording a game")
            return SaveResult.SAVED_WITHOUT_LAST_MODE
        return SaveResult.SAVED

    def edit_game(self, original: sqlite3.Row, data: dict) -> SaveResult:
        try:
            applied = self._repository.update_game(original, data)
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Failed to edit a game")
            return SaveResult.RETRY
        return SaveResult.SAVED if applied else SaveResult.CONFLICT

    def insert_game(self, data: dict) -> int:
        return self._repository.insert_game(data)

    def request_delete(
        self, confirm: Callable[[dict], bool], *, game_id: int | None = None
    ) -> SaveResult:
        """선택한 경기 또는 마지막 경기를 확인한 후 동일한 원본만 삭제한다."""
        try:
            row = self.get_last_game() if game_id is None else self.get_game(game_id)
        except (sqlite3.Error, OSError):
            logging.exception("Failed to load the match for deletion")
            return SaveResult.READ_FAILED
        if row is None:
            return SaveResult.CONFLICT
        if not confirm(dict(row)):
            return SaveResult.CANCELLED
        return self.delete_game(row, latest=game_id is None)

    def delete_game(self, original: sqlite3.Row, *, latest: bool = False) -> SaveResult:
        try:
            applied = self._repository.delete_game(original, latest=latest)
        except (sqlite3.Error, OSError, ValueError):
            logging.exception("Failed to delete a match")
            return SaveResult.RETRY
        return SaveResult.SAVED if applied else SaveResult.CONFLICT

    def get_game(self, game_id: int) -> sqlite3.Row | None:
        return self._repository.get_game(game_id)

    def get_last_game(self) -> sqlite3.Row | None:
        return self._repository.get_last_game()

    def active_modes(self) -> list[GameMode]:
        return [
            GameMode(
                id=str(row["id"]),
                standing_kind=StandingKind(row["standing_kind"]),
                display_name=str(row["display_name"]),
                play_context_id=row["play_context_id"],
                sort_order=int(row["sort_order"] or 0),
                is_active=bool(row["is_active"]),
                season_label=row["season_label"],
            )
            for row in self._repository.get_active_play_modes()
            if row["play_context_id"]
        ]

    def header(self, modes: list[GameMode]) -> GameHeader:
        return GameHeader(
            today=self._repository.get_today_record(),
            count=self._repository.count_games(),
            standings=[(mode, self._repository.last_value(mode)) for mode in modes],
        )

    def record_defaults(self, mode: GameMode) -> tuple[str, RecordBase]:
        return self._repository.get_last_my_deck(), RecordBase(
            mode, self._repository.last_value(mode)
        )

    def count_games(self, mode_id: str | None = None) -> int:
        return self._repository.count_games(mode_id)

    def revision(self) -> tuple[int, int]:
        return self._repository.revision()

    def get_record_page(
        self, mode_id: str | None, offset: int, limit: int
    ) -> list[sqlite3.Row]:
        return self._repository.get_record_page(mode_id, offset, limit)

    def get_all_games(self) -> list[sqlite3.Row]:
        return self._repository.get_all_games()

    @overload
    def get_analysis(
        self, view: Literal["overview"], mode_id: str | None = None
    ) -> a.Overview: ...

    @overload
    def get_analysis(
        self, view: Literal["decks"], mode_id: str | None = None
    ) -> a.DeckAnalysis: ...

    @overload
    def get_analysis(self, view: Literal["seasons"]) -> a.SeasonOptions: ...

    @overload
    def get_analysis(
        self, view: Literal["seasons"], mode_id: str, compare_mode_id: str
    ) -> a.SeasonComparison: ...

    def get_analysis(
        self, view: str, mode_id: str | None = None, compare_mode_id: str | None = None
    ) -> a.Analysis:
        return self._repository.get_analysis(view, mode_id, compare_mode_id)

    def get_play_modes(self) -> list[sqlite3.Row]:
        return self._repository.get_play_modes()

    def get_default_mode(self) -> str | None:
        return self._repository.get_default_mode()

    def set_default_mode(self, mode_id: str | None) -> None:
        self._repository.set_default_mode(mode_id)

    def resolve_default_mode_id(self, modes: list[GameMode]) -> str | None:
        return self._repository.resolve_default_mode_id([mode.id for mode in modes])

    def export_csv(self, path: str | Path) -> None:
        from . import export

        export.export_csv(path, self._repository.get_all_games())

    def export_xlsx(self, path: str | Path) -> None:
        from . import export

        export.export_xlsx(path, self._repository.get_all_games())

    def export_portable_archive(
        self,
        path: str | Path,
        *,
        profile_kind: ProfileKind = ProfileKind.GUEST,
    ) -> Path:
        from . import portable

        return portable.export_portable_archive(
            path,
            self._repository.get_all_games(),
            profile_kind=profile_kind,
        )
