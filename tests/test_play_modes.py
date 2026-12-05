import sqlite3
import unittest

from mdlogger.db import (
    get_active_play_modes,
    get_play_modes,
    resolve_default_mode_id,
    set_default_mode,
    set_last_used_mode,
)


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
