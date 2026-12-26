import sqlite3
import unittest

from mdlogger import db
from mdlogger.db import (
    get_active_play_modes,
    get_play_modes,
    resolve_default_mode_id,
    set_default_mode,
    set_last_used_mode,
)
from mdlogger.game_input import InputIssue, Points, build_game, visible_turns
from mdlogger.game_service import GameService, SaveResult, SqliteGameRepository
from mdlogger.models import GameMode, RecordBase, StandingKind


class PlayModeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(
            """
            CREATE TABLE play_modes (
                id TEXT PRIMARY KEY,
                sort_order INTEGER NOT NULL,
                is_active INTEGER NOT NULL
            );
            CREATE TABLE database_metadata (
                id INTEGER PRIMARY KEY,
                default_mode TEXT DEFAULT 'last_used',
                last_used_mode TEXT
            );
            INSERT INTO database_metadata (id) VALUES (1);
            """
        )
        self.conn.executemany(
            "INSERT INTO play_modes (id, sort_order, is_active) VALUES (?, ?, ?)",
            [
                ("rank-2026-11", 0, 0),
                ("rank-2026-10", 0, 0),
                ("rank-2026-12", 0, 1),
                ("rank-2027-01", 0, 1),
                ("rating-2026-11", 1, 0),
                ("rating-2026-12", 1, 1),
                ("rating-2027-01", 1, 1),
                ("dc-cup-2026-10", 2, 1),
            ],
        )

    def test_active_modes_order_newest_months_first_on_ties(self) -> None:
        self.assertEqual(
            [mode["id"] for mode in get_active_play_modes(self.conn)],
            [
                "rank-2027-01",
                "rank-2026-12",
                "rating-2027-01",
                "rating-2026-12",
                "dc-cup-2026-10",
            ],
        )

    def test_all_modes_order_active_first_then_by_sort_order_and_descending_id(
        self,
    ) -> None:
        self.assertEqual(
            [mode["id"] for mode in get_play_modes(self.conn)],
            [
                "rank-2027-01",
                "rank-2026-12",
                "rating-2027-01",
                "rating-2026-12",
                "dc-cup-2026-10",
                "rank-2026-11",
                "rank-2026-10",
                "rating-2026-11",
            ],
        )

    def test_last_used_monthly_mode_advances_during_overlap(self) -> None:
        for prefix in ("rank", "rating"):
            with self.subTest(prefix=prefix):
                set_last_used_mode(self.conn, f"{prefix}-2026-12")
                self.assertEqual(
                    resolve_default_mode_id(self.conn), f"{prefix}-2027-01"
                )

    def test_rating_preferences_advance_after_deactivation(self) -> None:
        self.conn.execute("UPDATE play_modes SET is_active=0 WHERE id LIKE '%-2026-12'")
        set_last_used_mode(self.conn, "rating-2026-12")
        self.assertEqual(resolve_default_mode_id(self.conn), "rating-2027-01")

        set_last_used_mode(self.conn, "rank-2026-12")
        set_default_mode(self.conn, "rating-2026-12")
        self.assertEqual(resolve_default_mode_id(self.conn), "rating-2027-01")

    def test_non_monthly_mode_stays_selected_while_active(self) -> None:
        set_last_used_mode(self.conn, "dc-cup-2026-10")
        self.assertEqual(resolve_default_mode_id(self.conn), "dc-cup-2026-10")

        self.conn.execute("UPDATE play_modes SET is_active=0 WHERE id='dc-cup-2026-10'")
        self.assertEqual(resolve_default_mode_id(self.conn), "rank-2027-01")

    def test_unavailable_future_default_falls_back_to_last_used(self) -> None:
        set_default_mode(self.conn, "rating-2027-02")
        set_last_used_mode(self.conn, "dc-cup-2026-10")
        self.assertEqual(resolve_default_mode_id(self.conn), "dc-cup-2026-10")

    def test_no_active_modes_returns_none(self) -> None:
        self.conn.execute("UPDATE play_modes SET is_active=0")
        set_default_mode(self.conn, "rating-2026-12")
        set_last_used_mode(self.conn, "rank-2026-12")
        self.assertIsNone(resolve_default_mode_id(self.conn))


class GameInputTests(unittest.TestCase):
    def test_record_base_and_delete_rollback(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        db.init_db(conn)
        games = GameService(SqliteGameRepository(conn))
        mode = next(m for m in games.active_modes() if m.id == "wcq-2026")
        _, base = games.record_defaults(mode)
        data = dict(
            standing_kind="event_points",
            play_context_id=mode.play_context_id,
            result="win",
            turn_order="first",
            my_deck="낙인",
            opp_deck="야미",
            turns=2,
            end_reason="regular",
            event_points_before=0,
            event_points_after=100,
        )
        self.assertIs(games.record_game(base, data), SaveResult.SAVED)
        self.assertEqual(games.record_game(base, data), RecordBase(mode, 100))
        conn.execute(
            "CREATE TRIGGER stop_delete BEFORE INSERT ON sync_outbox "
            "WHEN NEW.operation='delete' BEGIN SELECT RAISE(ABORT,'test'); END"
        )
        with self.assertLogs(level="ERROR"):
            self.assertIs(games.request_delete(lambda _: True), SaveResult.RETRY)
        self.assertEqual(games.count_games(), 1)
        self.assertEqual(
            [r[0] for r in conn.execute("SELECT operation FROM sync_outbox")],
            ["upsert"],
        )

    def test_delta_and_preserved_edit(self):
        self.assertEqual(Points(1000, "120", True).calculate("lose"), (1000, 880))
        loss = Points(100, "120", True)
        self.assertEqual(loss.calculate("lose"), InputIssue("delta", "negative"))
        self.assertEqual(loss.calculate("lose", rating=True), (100, -20))
        for turns in (None, 0, 100):
            original = dict(
                turns=turns,
                note=None,
                played_at="2026-12-01T12:00:00",
                event_points_before=None,
                event_points_after=880,
            )
            game = build_game(
                mode=GameMode("wcq-2026", StandingKind.EVENT_POINTS, "WCQ", "wcq_2026"),
                result="lose",
                turn_order="first",
                turns=visible_turns(turns),
                end_reason="regular",
                my_deck="낙인",
                opp_deck="야미",
                note="메모",
                memo_enabled=True,
                original=original,
                points=Points.edited(StandingKind.EVENT_POINTS, original, "", "880"),
            )
            assert isinstance(game, dict)
            self.assertIsNone(game["event_points_before"])
            self.assertEqual(
                (game["turns"], game["played_at"]), (turns, original["played_at"])
            )
