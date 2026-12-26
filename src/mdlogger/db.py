"""SQLite 데이터 계층: 스키마, CRUD, 통계 쿼리.

연결은 호출자가 ``connect()`` 로 만들어 함수에 넘긴다(테스트는 ``:memory:`` 사용).
played_at 은 로컬 ISO 타임스탬프 'YYYY-MM-DDTHH:MM:SS' 로 저장한다.
"""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from collections import deque
from datetime import date, datetime
from pathlib import Path
from typing import Literal, overload

from .analytics import RECENT_LIMIT, Analysis, Overview, Season, Summary, top_decks
from .environment import current_environment_id
from .migrations import MigrationResult, migrate
from .models import GameMode, RankStanding, RecordBase, RecordBaseChanged, StandingKind
from .paths import DB_PATH, ensure_data_dir, secure_data_file, secure_sidecars
from .settings import resolve_preferred_mode

# 내보내기/표시 공용 컬럼 순서 (spec §6.6 논리 재배치, score_after 제거)
COLUMNS = [
    "id",
    "played_at",
    "result",
    "standing_kind",
    "play_context_id",
    "turn_order",
    "my_deck",
    "opp_deck",
    "turns",
    "end_reason",
    "rank_tier_before",
    "rank_tier_after",
    "rank_division_before",
    "rank_division_after",
    "rating_before",
    "rating_after",
    "event_points_before",
    "event_points_after",
    "note",
]


def connect(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """연결 생성. 기본 경로일 때만 데이터 경로와 전용 권한을 보장한다."""
    is_default_path = db_path == DB_PATH
    if is_default_path:
        ensure_data_dir()
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    if db_path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    if is_default_path:
        secure_data_file(DB_PATH)
        secure_sidecars(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> MigrationResult:
    """지원되는 모든 구버전 DB를 최신 로컬 스키마로 올린다."""
    return migrate(conn)


def _timezone_offset_minutes() -> int:
    offset = datetime.now().astimezone().utcoffset()
    return int(offset.total_seconds() // 60) if offset is not None else 0


# sync_outbox 에 기록하는 payload 계약 버전 (spec §4.1, v1 → v2).
PAYLOAD_VERSION = 2


def _int_or_none(value) -> int | None:
    """정수 또는 None으로 정규화. 빈 문자열/None은 None으로."""
    if value is None or value == "":
        return None
    return int(value)


def validate_game_fields(data: dict) -> None:
    for key in ("my_deck", "opp_deck"):
        value = data.get(key)
        if not isinstance(value, str) or not re.fullmatch(r"\S+(?: \S+)*", value):
            raise ValueError("내 덱과 상대 덱을 선택하세요.")
    played = data.get("played_at")
    if (
        not isinstance(played, str)
        or len(played) != 19
        or datetime.fromisoformat(played).isoformat(timespec="seconds") != played
    ):
        raise ValueError("경기 시각이 올바르지 않습니다.")


def _payload(data: dict) -> dict:
    """insert/update 바인딩용 정규화 페이로드.

    모드(``standing_kind``)에 따라 해당 전후 스냅샷 필드만 채운다 (spec §2.4,
    §2.5-1). ``score_after``는 컬럼 자체가 없다(레거시 없음, 정책 B-a').
    """
    payload = {
        "played_at": data.get(
            "played_at", datetime.now().isoformat(timespec="seconds")
        ),
        "result": data["result"],
        "turn_order": data["turn_order"],
        "my_deck": data.get("my_deck"),
        "opp_deck": data.get("opp_deck"),
        "turns": _int_or_none(data["turns"]),
        "end_reason": data["end_reason"],
        "note": data.get("note", ""),
        "standing_kind": data.get("standing_kind"),
        "play_context_id": data.get("play_context_id"),
        "rank_tier_before": None,
        "rank_tier_after": None,
        "rank_division_before": None,
        "rank_division_after": None,
        "rating_before": None,
        "rating_after": None,
        "event_points_before": None,
        "event_points_after": None,
    }
    validate_game_fields(payload)
    kind = payload["standing_kind"]
    if kind == StandingKind.EVENT_POINTS.value:
        payload["event_points_before"] = _int_or_none(data.get("event_points_before"))
        payload["event_points_after"] = _int_or_none(data.get("event_points_after"))
    elif kind == StandingKind.RANK.value:
        payload["rank_tier_before"] = data.get("rank_tier_before")
        payload["rank_tier_after"] = data.get("rank_tier_after")
        payload["rank_division_before"] = _int_or_none(data.get("rank_division_before"))
        payload["rank_division_after"] = _int_or_none(data.get("rank_division_after"))
    elif kind == StandingKind.RATING.value:
        payload["rating_before"] = _int_or_none(data.get("rating_before"))
        payload["rating_after"] = _int_or_none(data.get("rating_after"))
    else:
        raise ValueError(f"유효하지 않은 standing_kind: {kind!r}")
    return payload


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _enqueue_game_change(
    conn: sqlite3.Connection, game_id: int, operation: str, created_at: str
) -> None:
    row = conn.execute("SELECT * FROM games WHERE id=?", (game_id,)).fetchone()
    if row is None:
        raise RuntimeError(f"Game {game_id} does not exist")
    conn.execute(
        """
        INSERT INTO sync_outbox
            (game_sync_id, operation, payload_version, payload, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            row["sync_id"],
            operation,
            PAYLOAD_VERSION,
            # SQLite can reuse outbox IDs after an acknowledgement. A later
            # guest edit or withdrawal must not replay the previous receipt.
            json.dumps(
                {**dict(row), "_change_id": uuid.uuid4().hex},
                ensure_ascii=False,
                separators=(",", ":"),
            ),
            created_at,
        ),
    )


def _environment_id() -> str | None:
    """신규 기록에 부여할 현재 환경 version id(없으면 None). 테스트 주입용."""
    return current_environment_id()


def insert_game(
    conn: sqlite3.Connection, data: dict, *, expected: RecordBase | None = None
) -> int:
    payload = _payload(data)
    changed_at = _now_iso()
    payload.update(
        sync_id=str(uuid.uuid4()),
        local_updated_at=changed_at,
        sync_status="pending",
        timezone_offset_minutes=_timezone_offset_minutes(),
        environment_version_id=_environment_id(),
    )
    with conn:
        if expected is not None:
            # 통계 창과 동기화 작업이 기준 확인과 삽입 사이에 끼어들지 못하게 한다.
            conn.execute("BEGIN IMMEDIATE")
            mode = expected.mode
            if (
                not mode.play_context_id
                or payload["play_context_id"] != mode.play_context_id
                or payload["standing_kind"] != mode.standing_kind.value
                or not conn.execute(
                    "SELECT 1 FROM play_modes WHERE id=? AND play_context_id=?"
                    " AND standing_kind=? AND is_active=1",
                    (mode.id, mode.play_context_id, mode.standing_kind.value),
                ).fetchone()
            ):
                raise RecordBaseChanged(None)
            current = last_value(conn, mode)
            if current != expected.value:
                raise RecordBaseChanged(RecordBase(mode, current))
        cur = conn.execute(
            """
            INSERT INTO games
                (played_at, result, turn_order, my_deck, opp_deck, turns,
                 end_reason, note, standing_kind, play_context_id,
                 rank_tier_before, rank_tier_after,
                 rank_division_before, rank_division_after,
                 rating_before, rating_after,
                 event_points_before, event_points_after,
                 sync_id, local_updated_at, sync_status,
                 timezone_offset_minutes, environment_version_id)
            VALUES
                (:played_at, :result, :turn_order, :my_deck, :opp_deck, :turns,
                 :end_reason, :note, :standing_kind, :play_context_id,
                 :rank_tier_before, :rank_tier_after,
                 :rank_division_before, :rank_division_after,
                 :rating_before, :rating_after,
                 :event_points_before, :event_points_after,
                 :sync_id, :local_updated_at, :sync_status,
                 :timezone_offset_minutes, :environment_version_id)
            """,
            payload,
        )
        if cur.lastrowid is None:
            raise RuntimeError("SQLite did not return an inserted row ID")
        game_id = cur.lastrowid
        _enqueue_game_change(conn, game_id, "upsert", changed_at)
    return game_id


def _matches_snapshot(
    conn: sqlite3.Connection,
    game_id: int,
    expected: sqlite3.Row,
    *,
    latest: bool = False,
) -> bool:
    """Compare the confirmed row under the write lock, ignoring sync metadata."""
    current = get_last_game(conn) if latest else get_game(conn, game_id)
    return (
        current is not None
        and current["id"] == game_id
        and current["sync_id"] == expected["sync_id"]
        and all(current[key] == expected[key] for key in COLUMNS)
    )


def update_game(
    conn: sqlite3.Connection,
    game_id: int,
    data: dict,
    *,
    expected: sqlite3.Row | None = None,
) -> bool:
    payload = _payload(data)
    changed_at = _now_iso()
    payload.update(id=game_id, local_updated_at=changed_at)
    with conn:
        if expected is not None:
            conn.execute("BEGIN IMMEDIATE")
            if not _matches_snapshot(conn, game_id, expected):
                return False
        cursor = conn.execute(
            """
            UPDATE games SET
                played_at=:played_at, result=:result, turn_order=:turn_order,
                my_deck=:my_deck, opp_deck=:opp_deck, turns=:turns,
                end_reason=:end_reason, note=:note,
                standing_kind=:standing_kind, play_context_id=:play_context_id,
                rank_tier_before=:rank_tier_before,
                rank_tier_after=:rank_tier_after,
                rank_division_before=:rank_division_before,
                rank_division_after=:rank_division_after,
                rating_before=:rating_before, rating_after=:rating_after,
                event_points_before=:event_points_before,
                event_points_after=:event_points_after,
                local_updated_at=:local_updated_at, sync_status='pending',
                last_sync_error=NULL
            WHERE id=:id AND deleted_at IS NULL
            """,
            payload,
        )
        if cursor.rowcount != 1:
            raise KeyError(f"Game {game_id} does not exist")
        _enqueue_game_change(conn, game_id, "upsert", changed_at)
    return True


def delete_game(
    conn: sqlite3.Connection,
    game_id: int,
    *,
    expected: sqlite3.Row | None = None,
    latest: bool = False,
) -> bool:
    changed_at = _now_iso()
    with conn:
        if expected is not None:
            conn.execute("BEGIN IMMEDIATE")
            if not _matches_snapshot(conn, game_id, expected, latest=latest):
                return False
        cursor = conn.execute(
            """
            UPDATE games
            SET deleted_at=?, local_updated_at=?, sync_status='pending',
                last_sync_error=NULL
            WHERE id=? AND deleted_at IS NULL
            """,
            (changed_at, changed_at, game_id),
        )
        if cursor.rowcount != 1:
            raise KeyError(f"Game {game_id} does not exist")
        _enqueue_game_change(conn, game_id, "delete", changed_at)
    return True


def get_game(conn: sqlite3.Connection, game_id: int) -> sqlite3.Row | None:
    """id 로 단일 레코드 조회(없으면 None)."""
    return conn.execute(
        "SELECT * FROM games WHERE id=? AND deleted_at IS NULL", (game_id,)
    ).fetchone()


def get_last_game(conn: sqlite3.Connection) -> sqlite3.Row | None:
    """가장 최근 레코드 1건(없으면 None). 되돌리기 확인 표시용."""
    return conn.execute(
        "SELECT * FROM games WHERE deleted_at IS NULL"
        " ORDER BY played_at DESC, sync_id DESC LIMIT 1"
    ).fetchone()


# 존재하지 않는 모드/문맥을 표시하는 sentinel. 실제 play_context_id와 겹치지
# 않는 값으로, SQL 필터에 그대로 전달되어도 매칭되는 행이 없어 빈 결과가 된다.
_UNKNOWN_CONTEXT = "\x00__unknown_mode__"


def _resolve_context(conn: sqlite3.Connection, mode_id: str | None) -> str | None:
    """play_modes.id → play_context_id.

    - ``mode_id=None``(전체)이면 ``None``을 돌려준다.
    - 존재하지 않는 모드나 ``play_context_id``가 NULL인 모드는 실제 문맥과
      절대 겹치지 않는 sentinel("``_UNKNOWN_CONTEXT``")을 돌려준다. 호출부는
      ``ctx is not None`` 필터를 그대로 적용해 '알 수 없는 모드는 빈 결과'가 되고,
      전체 통계로 오인하지 않는다(spec §5.7, §5.8).
    """
    if mode_id is None:
        return None
    row = conn.execute(
        "SELECT play_context_id FROM play_modes WHERE id=?", (mode_id,)
    ).fetchone()
    if row is None or row["play_context_id"] is None:
        return _UNKNOWN_CONTEXT
    return str(row["play_context_id"])


def get_last_score(conn: sqlite3.Connection, mode_id: str | None = None) -> int:
    """해당 점수 모드(문맥)의 마지막 누적 점수(없으면 0). 점수 프리필 기준 (spec §5.1)."""
    return _last_score(conn, _resolve_context(conn, mode_id))


def _last_score(conn: sqlite3.Connection, ctx: str | None) -> int:
    if ctx is None:
        row = conn.execute(
            "SELECT event_points_after FROM games WHERE deleted_at IS NULL"
            " AND event_points_after IS NOT NULL"
            " ORDER BY played_at DESC, sync_id DESC LIMIT 1"
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT event_points_after FROM games WHERE deleted_at IS NULL"
            " AND play_context_id=? AND event_points_after IS NOT NULL"
            " ORDER BY played_at DESC, sync_id DESC LIMIT 1",
            (ctx,),
        ).fetchone()
    if row is None or row["event_points_after"] is None:
        return 0
    return int(row["event_points_after"])


def get_last_standing(conn: sqlite3.Connection, mode_id: str) -> tuple[str, int] | None:
    """해당 시즌 랭크 모드의 마지막 (티어, 단계). 없으면 None (spec §5.2)."""
    return _last_standing(conn, _resolve_context(conn, mode_id))


def _last_standing(conn: sqlite3.Connection, ctx: str | None) -> tuple[str, int] | None:
    if ctx is None:
        return None
    row = conn.execute(
        "SELECT rank_tier_after, rank_division_after FROM games"
        " WHERE deleted_at IS NULL AND play_context_id=?"
        " AND rank_tier_after IS NOT NULL AND rank_division_after IS NOT NULL"
        " ORDER BY played_at DESC, sync_id DESC LIMIT 1",
        (ctx,),
    ).fetchone()
    if (
        row is None
        or row["rank_tier_after"] is None
        or row["rank_division_after"] is None
    ):
        return None
    return str(row["rank_tier_after"]), int(row["rank_division_after"])


def get_last_rating(conn: sqlite3.Connection, mode_id: str) -> int | None:
    """해당 시즌 레이팅 모드의 마지막 rating_after. 없으면 None (spec §5.3)."""
    return _last_rating(conn, _resolve_context(conn, mode_id))


def _last_rating(conn: sqlite3.Connection, ctx: str | None) -> int | None:
    if ctx is None:
        return None
    row = conn.execute(
        "SELECT rating_after FROM games WHERE deleted_at IS NULL AND play_context_id=?"
        " AND rating_after IS NOT NULL"
        " ORDER BY played_at DESC, sync_id DESC LIMIT 1",
        (ctx,),
    ).fetchone()
    if row is None or row["rating_after"] is None:
        return None
    return int(row["rating_after"])


def last_value(conn: sqlite3.Connection, mode: GameMode) -> RankStanding | int | None:
    """이미 읽은 모드의 문맥을 사용한다. 문맥이 없으면 전체 모드로 조회하지 않는다."""
    context = mode.play_context_id
    if context is None:
        return 0 if mode.standing_kind is StandingKind.EVENT_POINTS else None
    if mode.standing_kind is StandingKind.RANK:
        rank = _last_standing(conn, context)
        return RankStanding(*rank) if rank else None
    if mode.standing_kind is StandingKind.RATING:
        return _last_rating(conn, context)
    return _last_score(conn, context)


def get_play_modes(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """전체 모드 기준정보 (로컬 play_modes 캐시, 활성 모드 우선)."""
    return conn.execute(
        "SELECT * FROM play_modes ORDER BY is_active DESC, sort_order ASC, id DESC"
    ).fetchall()


def get_active_play_modes(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """활성 모드만 (A3). 선택·기록 가능한 모드 목록."""
    return conn.execute(
        "SELECT * FROM play_modes WHERE is_active=1 ORDER BY sort_order ASC, id DESC"
    ).fetchall()


def get_default_mode(conn: sqlite3.Connection) -> str | None:
    """database_metadata.default_mode (play_modes.id 또는 'last_used')."""
    row = conn.execute(
        "SELECT default_mode FROM database_metadata WHERE id=1"
    ).fetchone()
    return row["default_mode"] if row is not None else None


def set_default_mode(conn: sqlite3.Connection, mode_id: str | None) -> None:
    with conn:
        conn.execute(
            "UPDATE database_metadata SET default_mode=? WHERE id=1", (mode_id,)
        )


def get_last_used_mode(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT last_used_mode FROM database_metadata WHERE id=1"
    ).fetchone()
    return row["last_used_mode"] if row is not None else None


def set_last_used_mode(conn: sqlite3.Connection, mode_id: str | None) -> None:
    with conn:
        conn.execute(
            "UPDATE database_metadata SET last_used_mode=? WHERE id=1", (mode_id,)
        )


def resolve_default_mode_id(
    conn: sqlite3.Connection, active_ids: list[str] | None = None
) -> str | None:
    """앱 시작 시 사용할 기본 모드 id를 결정한다 (spec §6.1).

    default_mode, last_used_mode, 첫 활성 모드 순으로 선택한다.
    월별 모드는 같은 종류의 최신 활성 시즌으로 이어진다.
    """
    if active_ids is None:
        active_ids = [str(mode["id"]) for mode in get_active_play_modes(conn)]
    if not active_ids:
        return None

    preferences = conn.execute(
        "SELECT default_mode, last_used_mode FROM database_metadata WHERE id=1"
    ).fetchone()
    if preferences is None:
        return active_ids[0]
    return (
        resolve_preferred_mode(preferences["default_mode"], active_ids)
        or resolve_preferred_mode(preferences["last_used_mode"], active_ids)
        or active_ids[0]
    )


def get_last_my_deck(conn: sqlite3.Connection) -> str:
    """가장 최근 레코드의 내 덱(없으면 ""). 내 덱 프리필 기준."""
    row = conn.execute(
        "SELECT my_deck FROM games WHERE deleted_at IS NULL"
        " ORDER BY played_at DESC, sync_id DESC LIMIT 1"
    ).fetchone()
    if row is None or row["my_deck"] is None:
        return ""
    return str(row["my_deck"])


def get_today_record(conn: sqlite3.Connection) -> tuple[int, int]:
    """오늘(로컬) 승/패 수."""
    today = date.today().isoformat()
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(result='win'), 0)  AS wins,
            COALESCE(SUM(result='lose'), 0) AS losses
        FROM games
        WHERE deleted_at IS NULL AND played_at >= ? AND played_at < date(?, '+1 day')
        """,
        (today, today),
    ).fetchone()
    return int(row["wins"]), int(row["losses"])


def count_games(conn: sqlite3.Connection, mode_id: str | None = None) -> int:
    if mode_id is not None:
        return conn.execute(
            "SELECT count(*) FROM games WHERE deleted_at IS NULL AND play_context_id=?",
            (_resolve_context(conn, mode_id),),
        ).fetchone()[0]
    return int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM games WHERE deleted_at IS NULL"
        ).fetchone()["n"]
    )


def get_record_page(
    conn: sqlite3.Connection, mode_id: str | None, offset: int, limit: int
) -> list[sqlite3.Row]:
    """Use the export order, but only read display fields for the requested rows."""
    if offset < 0 or limit <= 0:
        raise ValueError("Invalid record range")
    context = _resolve_context(conn, mode_id)
    condition = "" if context is None else " AND play_context_id=?"
    params = () if context is None else (context,)
    return conn.execute(
        f"""SELECT id, played_at, result, play_context_id, standing_kind, turn_order,
                   my_deck, opp_deck, turns, end_reason, rank_tier_before, rank_division_before,
                   rank_tier_after, rank_division_after, rating_after, event_points_before,
                   event_points_after, note
            FROM games WHERE deleted_at IS NULL{condition}
            ORDER BY played_at, sync_id LIMIT ? OFFSET ?""",
        (*params, limit, offset),
    ).fetchall()


def get_all_games(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM games WHERE deleted_at IS NULL ORDER BY played_at ASC, sync_id ASC"
    ).fetchall()


@overload
def get_analysis(
    conn: sqlite3.Connection, view: Literal["overview"], mode_id: str | None = None
) -> Overview: ...


@overload
def get_analysis(
    conn: sqlite3.Connection,
    view: str,
    mode_id: str | None = None,
    compare_mode_id: str | None = None,
) -> Analysis: ...


def get_analysis(
    conn: sqlite3.Connection,
    view: str,
    mode_id: str | None = None,
    compare_mode_id: str | None = None,
) -> Analysis:
    """Read a single profile snapshot. Do not load notes, sync IDs or outbox payloads."""
    conn.execute("SAVEPOINT personal_analysis")
    try:
        if view == "seasons":
            if (mode_id is None) != (compare_mode_id is None):
                raise ValueError("Select two modes")
            available = conn.execute(
                """SELECT m.*, COUNT(g.id) AS games, MAX(g.played_at) AS last_played_at
                   FROM play_modes m LEFT JOIN games g
                     ON g.play_context_id=m.play_context_id AND g.deleted_at IS NULL
                     AND g.result IN ('win','lose')
                   WHERE COALESCE(m.play_context_id,'') <> ''
                   GROUP BY m.id ORDER BY m.id DESC"""
            ).fetchall()
            options = {
                row["id"]: row
                for row in available
                if row["standing_kind"] == "event_points"
                or (
                    row["id"].startswith(row["standing_kind"] + "-")
                    and re.fullmatch(
                        r"(rank|rating)-[0-9]{4}-(0[1-9]|1[0-2])", row["id"]
                    )
                )
            }
            choices = list(options.values())
            if mode_id is not None and compare_mode_id is not None:
                a, b = options.get(mode_id), options.get(compare_mode_id)
                if (
                    not a
                    or not b
                    or a["standing_kind"] != b["standing_kind"]
                    or a["play_context_id"] == b["play_context_id"]
                ):
                    raise ValueError("Incompatible modes")
                return {
                    "available": choices,
                    "a": _season(conn, a["play_context_id"]),
                    "b": _season(conn, b["play_context_id"]),
                }
            return {"available": choices}

        context = _resolve_context(conn, mode_id)
        if compare_mode_id is not None or context in (_UNKNOWN_CONTEXT, ""):
            raise ValueError("Invalid mode")
        if view == "overview":
            return _analysis_result(conn, context)
        if view == "decks":
            rows = conn.execute(
                """SELECT my_deck,opp_deck,turn_order,COUNT(*) AS games,SUM(result='win') AS wins
                   FROM games WHERE deleted_at IS NULL AND result IN ('win','lose')
                     AND (? IS NULL OR play_context_id=?)
                   GROUP BY my_deck,opp_deck,turn_order""",
                (context, context),
            ).fetchall()
            return {"pairs": rows}
        raise ValueError("Invalid view")
    finally:
        conn.execute("RELEASE personal_analysis")


def _ordered_games(
    conn: sqlite3.Connection, context: str | None, extra: str
) -> tuple[Summary, str, list[sqlite3.Row]]:
    rows = conn.execute(
        f"""SELECT result,turn_order,turns{extra} FROM games
            WHERE deleted_at IS NULL AND result IN ('win','lose')
              AND (? IS NULL OR play_context_id=?)
            ORDER BY played_at, sync_id""",
        (context, context),
    )
    # 전체 모드는 그래프가 없어 모든 행을 보관할 필요가 없다.
    kept: list[sqlite3.Row] | deque[sqlite3.Row] = (
        [] if context is not None else deque(maxlen=RECENT_LIMIT)
    )
    summary = Summary()
    outcomes = bytearray()
    win, loss = ord("W"), ord("L")
    for row in rows:
        # The first three columns are the same in every projection.
        won = row[0] == "win"
        summary.add(1, won, row[1], row[2])
        outcomes.append(win if won else loss)
        kept.append(row)
    return (
        summary,
        outcomes.decode("ascii"),
        kept if isinstance(kept, list) else list(kept),
    )


def _analysis_result(conn: sqlite3.Connection, context: str | None) -> Overview:
    extra = (
        ", played_at, standing_kind, rank_tier_after, rank_division_after, rating_after, event_points_after"
        if context
        else ""
    )
    summary, outcomes, rows = _ordered_games(conn, context, extra)
    return {
        "summary": summary,
        "outcomes": outcomes,
        "recent_rows": rows[-RECENT_LIMIT:] if context else rows,
        "series": rows if context else [],
    }


def _season(conn: sqlite3.Connection, context: str) -> Season:
    summary, outcomes, rows = _ordered_games(conn, context, ", my_deck, opp_deck")
    return {
        "summary": summary,
        "outcomes": outcomes,
        "top_my": top_decks(row["my_deck"] for row in rows),
        "top_opp": top_decks(row["opp_deck"] for row in rows),
    }
