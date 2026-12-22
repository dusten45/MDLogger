import sqlite3
import unittest

from mdlogger import db
from mdlogger.migrations import has_current_games, transition_games


class GameEpochTests(unittest.TestCase):
    def test_atomic_and_once_only(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        db.init_db(conn)
        conn.executescript("""
            UPDATE database_metadata SET game_epoch=NULL, owner_id='owner';
            UPDATE sync_state SET last_pulled_version=80, initial_sync_completed=1;
            INSERT INTO games (note, sync_id, deleted_at) VALUES ('old','a',NULL),('deleted','b','2025');
            INSERT INTO sync_outbox(game_sync_id,operation,payload_version,payload,created_at)
                VALUES('a','upsert',2,'{}','2025');
            INSERT INTO sync_conflicts(game_sync_id,local_payload,remote_payload,detected_at)
                VALUES('a','{}','{}','2025');
        """)

        def transition():
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                transition_games(conn)

        conn.execute("""CREATE TRIGGER stop BEFORE UPDATE OF game_epoch ON database_metadata
            BEGIN SELECT RAISE(ABORT,'interrupted'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            transition()
        self.assertFalse(has_current_games(conn))
        self.assertEqual(db.count_games(conn), 1)
        conn.execute("DROP TRIGGER stop")
        transition()
        for table in ("games", "sync_outbox", "sync_conflicts"):
            self.assertFalse(conn.execute(f"SELECT 1 FROM {table}").fetchone())
        self.assertEqual(
            conn.execute("SELECT last_pulled_version FROM sync_state").fetchone()[0], 0
        )
        self.assertEqual(
            conn.execute("SELECT owner_id FROM database_metadata").fetchone()[0],
            "owner",
        )
        conn.execute("INSERT INTO games (my_deck) VALUES ('낙인 드래곤테일')")
        conn.commit()
        transition()
        self.assertEqual(db.get_last_my_deck(conn), "낙인 드래곤테일")
