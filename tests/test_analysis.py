import json
import unittest
from pathlib import Path

from mdlogger import analytics as a
from mdlogger import db
from mdlogger.deck_selection import catalog_overlaps, parse_deck, serialize_deck
from mdlogger.decks import load_decks

CASES = json.loads(
    Path(__file__).with_name("analysis_cases.json").read_text(encoding="utf-8")
)


class AnalysisTests(unittest.TestCase):
    def test_ordered_results_and_recent_sample(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        db.init_db(conn)
        outcomes = CASES["outcomes"]
        # The same local timestamp, inserted in reverse UUID order.
        conn.executemany(
            """
            INSERT INTO games (sync_id,played_at,result,turn_order,turns)
            VALUES(?, '2026-12-04T12:34:56', ?, ?, ?)
        """,
            [
                (
                    f"00000000-0000-4000-8000-{i:012d}",
                    "win" if r == "W" else "lose",
                    "first" if i % 2 else "second",
                    5 if i <= 2 else 2,
                )
                for i, r in reversed(list(enumerate(outcomes, 1)))
            ],
        )
        data = db.get_analysis(conn, "overview")
        self.assertEqual(data["outcomes"], outcomes)
        recent = a.summarize(data["recent_rows"][-10:])
        self.assertEqual(
            [
                a.difference(data["summary"], recent, key)
                for key in ("overall", "first", "second", "turns")
            ],
            CASES["deltas"],
        )
        self.assertEqual(a.streaks(outcomes), ("W", 3, 3, 2))
        self.assertEqual(a.rolling_wins(outcomes, 10), [6, 6, 6])
        for wins, games, expected in CASES["intervals"]:
            self.assertEqual(a.interval(wins, games), expected)

    def test_decks_and_matchups(self):
        themes = load_decks()
        self.assertFalse(catalog_overlaps(themes))
        for keys, text in CASES["decks"]:
            self.assertEqual(serialize_deck(keys), text)
            self.assertEqual(parse_deck(text, themes), tuple(sorted(set(keys))))
        model = a.Matchups(CASES["pairs"], themes)
        for mine, op, other, op2, games, wins in CASES["filters"]:
            left = a.DeckFilter(parse_deck(mine, themes), op)
            right = a.DeckFilter(parse_deck(other, themes), op2)
            mine, opponents = model.filter(left, right)
            for deck, summary in mine:
                focused = model.opponents(deck, left, right)
                self.assertEqual(sum(s.games for _, s in focused), summary.games)
            for groups in (mine, opponents):
                self.assertEqual(
                    (sum(s.games for _, s in groups), sum(s.wins for _, s in groups)),
                    (games, wins),
                )
