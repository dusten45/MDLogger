import os
import unittest
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics, QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from mdlogger.decks import load_decks
from mdlogger.game_service import GameService
from mdlogger.i18n import UiLanguage, install_translators
from mdlogger.models import GameMode, StandingKind
from mdlogger.ui.detail_form import DetailForm
from mdlogger.ui.detail_view import DetailView
from mdlogger.ui.main_window import MainWindow
from mdlogger.ui.theme import apply_theme


class AnalysisUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = QApplication.instance()
        cls.app = app if isinstance(app, QApplication) else QApplication([])
        if os.name == "nt" and not QFontMetrics(cls.app.font()).inFont("한"):
            fonts = Path(os.environ["SystemRoot"]) / "Fonts"
            for font in ("malgun.ttf", "malgunbd.ttf", "YuGothR.ttc"):
                if (fonts / font).is_file():
                    QFontDatabase.addApplicationFont(str(fonts / font))
            cls.app.setFont(QFont("Malgun Gothic", 10))
        cls.theme = apply_theme(cls.app)

    def tearDown(self):
        install_translators(self.app, UiLanguage.KO)
        for window in self.app.topLevelWidgets():
            window.close()
            window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def test_add_and_cancel_with_ime(self):
        view = DetailView(load_decks())
        view.resize(380, 460)
        form = view.form
        form.reset(my_deck="낙인 블랙 매지션")
        view.show()
        self.app.processEvents()
        self.assertEqual(form._my_deck.resolve(), "낙인 블랙 매지션")
        self.assertIsNone(form._deck.resolve())
        field = form._deck
        line = field._search
        line.setFocus()
        line.setText("Dracotail")
        QTest.keyClick(line, Qt.Key.Key_Down)
        QTest.keyClick(line, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(field.resolve(), "드래곤테일")
        self.assertTrue(field._popup.isVisible())
        commit = QInputMethodEvent()
        commit.setCommitString("낙인")
        self.app.sendEvent(line, commit)
        QTest.keyClick(line, Qt.Key.Key_Down)
        QTest.keyClick(line, Qt.Key.Key_Return)
        self.assertEqual(field.resolve(), "낙인 드래곤테일")
        self.assertFalse(field._popup.isVisible())
        line.setText("야미")
        QTest.keyClick(line, Qt.Key.Key_Down)
        QTest.keyClick(line, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClick(line, Qt.Key.Key_Escape)
        self.assertEqual(field.resolve(), "낙인 드래곤테일")
        self.app.processEvents()
        self.assertGreater(view._scroll.verticalScrollBar().maximum(), 0)
        self.assertEqual(
            view._confirm.visibleRegion().boundingRect(), view._confirm.rect()
        )

    def test_event_delta_limit(self):
        form = DetailForm(load_decks())
        form.set_mode(
            GameMode("wcq-2026", StandingKind.EVENT_POINTS, "WCQ", "wcq_2026")
        )
        form.reset(score_base=200, my_deck="백룡")
        form._deck.set_deck("염왕")
        form.set_result("win")
        form._score_delta_input.setText("１２３")
        self.assertIsNone(form.values())
        form._score_delta_input.setText("99999999")
        self.assertIsNone(form.values())
        self.assertIn("9,999,999", form.validation_error() or "")
        form._score_delta_input.setText("9999999")
        self.assertIsNotNone(form.values())
        form.set_result("lose")
        self.assertIsNone(form.values())

    def test_swap_events(self):
        games = GameService.open(":memory:")
        self.addCleanup(games.close)
        for i, result in enumerate(("win", "lose", "win")):
            games.insert_game(
                {
                    "played_at": f"2026-08-01T12:00:0{i}",
                    "standing_kind": "event_points",
                    "play_context_id": "dc_cup_2026_08" if i < 2 else "wcq_2026",
                    "result": result,
                    "turn_order": "first",
                    "turns": 2,
                    "end_reason": "regular",
                    "my_deck": "백룡",
                    "opp_deck": "염왕",
                }
            )
        main = MainWindow(games, load_decks())
        main.open_stats()
        window = main._stats
        assert window is not None
        self.assertIsNone(window._seasons)
        window._subtabs.setCurrentIndex(2)
        panel = window._seasons
        assert panel is not None
        panel.kind.setCurrentIndex(panel.kind.findData("event_points"))
        first = panel.a.currentData(), panel.b.currentData()
        for expected, change in ((first[::-1], "−50.0%p"), (first, "+50.0%p")):
            panel.swap.click()
            self.assertEqual((panel.a.currentData(), panel.b.currentData()), expected)
            cell = panel.table.item(3, 3)
            assert cell is not None
            self.assertEqual(cell.text(), change)

        self.assertIsNone(window._records)
        window._tabs.setCurrentIndex(1)
        window._mode_filter.setCurrentIndex(window._mode_filter.findData("wcq-2026"))
        records = window._records
        assert records is not None
        self.assertEqual(records.rowCount(), 1)
        last = games.get_last_game()
        assert last is not None
        self.assertEqual(records.index(0, 0).data(Qt.ItemDataRole.UserRole), last["id"])
        window.close()
        games.delete_game(last)
        main.open_stats()
        self.assertIs(main._stats, window)
        self.assertEqual(records.rowCount(), 0)
