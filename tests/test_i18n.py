import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import (
    QApplication,
    QDialogButtonBox,
    QLineEdit,
    QMessageBox,
    QPushButton,
)
from shiboken6 import isValid

from mdlogger.app import _show_startup_problem
from mdlogger.app_settings import (
    DEVICE_KEYS,
    PREFERENCE_KEYS,
    SettingsRepository,
    UiLanguage,
)
from mdlogger.decks import bundled_catalog, bundled_deck_translations
from mdlogger.game_sync.models import SyncConflict
from mdlogger.i18n import (
    MESSAGE_CATALOG,
    current_ui_language,
    deck_display_name,
    extract_placeholders,
    install_translators,
    mode_display_name,
    resolve_deck_input,
)
from mdlogger.portable import PortableArchiveError, PortableArchiveErrorKind
from mdlogger.remote.settings_sync import SettingsSyncError
from mdlogger.ui.account_views import ConflictDialog
from mdlogger.ui.portable_import_dialog import PortableImportDialog
from mdlogger.ui.settings_window import SettingsWindow
from mdlogger.update_controller import _update_error_message
from mdlogger.updater import UpdateError, UpdateErrorKind


class LocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        app = QApplication.instance()
        cls.app = app if isinstance(app, QApplication) else QApplication([])

    def tearDown(self) -> None:
        # 앱보다 창을 먼저 정리하고, 그동안 파이썬 래퍼를 유지한다.
        widgets = self.app.allWidgets()
        for widget in widgets:
            if isValid(widget):
                widget.close()
        for widget in widgets:
            if isValid(widget) and widget.isWindow():
                widget.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()
        install_translators(self.app, UiLanguage.KO)

    def test_catalog_and_substitutions(self) -> None:
        for source, entry in MESSAGE_CATALOG.items():
            for language in UiLanguage:
                with self.subTest(source=source, language=language):
                    self.assertTrue(entry[language].strip())
                    self.assertEqual(
                        extract_placeholders(entry[language]),
                        extract_placeholders(source),
                    )

    def test_bundled_theme_labels_resolve_without_legacy_combinations(self) -> None:
        candidates = bundled_catalog() or []
        translations = bundled_deck_translations()
        self.assertTrue(candidates)
        self.assertLessEqual(set(candidates), translations.keys())
        # Legacy combinations can share a label with canonical multi-theme names.
        self.assertNotIn("낙인드테", candidates)
        self.assertEqual(
            deck_display_name("낙인 드래곤테일", "en"), "Branded Dracotail"
        )
        self.assertEqual(
            deck_display_name("낙인 드래곤테일", "ja"), "烙印 ドラゴンテイル"
        )
        self.assertEqual(
            resolve_deck_input("Branded Yummy", ["낙인 야미"], "en"), "낙인 야미"
        )
        for key in candidates:
            for language in ("en", "ja"):
                with self.subTest(deck=key, language=language):
                    label = deck_display_name(key, language)
                    self.assertTrue(label.strip())
                    self.assertNotRegex(label, "[가-힣]")
                    self.assertEqual(
                        resolve_deck_input(label, candidates, language), key
                    )

    def test_community_deck_names_resolve_to_existing_keys(self) -> None:
        candidates = [
            "킬러튠",
            "엘펜튠",
            "천년 사안",
            "스네이크아이",
            "낙인드테",
            "백아",
            "하얀 숲",
            "팬혐맬",
            "팬텀나이츠",
            "맬리스",
        ]
        for key, en, ja, alias in (
            ("킬러튠", "Kewl Tune", "キラーチューン", "Killer Tune"),
            (
                "엘펜튠",
                "Elfnote Kewl Tune",
                "エルフェンノーツキラーチューン",
                "エルフーン",
            ),
            (
                "천년 사안",
                "Millennium Fiendsmith Snake-Eye",
                "千年スネークアイ",
                "千スネ",
            ),
            ("낙인드테", "Branded Dracotail", "烙印ドラゴンテイル", "烙印ドラテ"),
            ("백아", "Winter Raven", "白鴉", "White Crow"),
            (
                "팬혐맬",
                "Phantom Knights Radiant Typhoon Maliss",
                "幻影騎士団＋絢嵐＋M∀LICE",
                "絢嵐マリス",
            ),
        ):
            with self.subTest(deck=key):
                self.assertEqual(deck_display_name(key, "en"), en)
                self.assertEqual(deck_display_name(key, "ja"), ja)
                self.assertEqual(deck_display_name(key, "ko"), key)
                for query in (en, ja, alias):
                    self.assertEqual(resolve_deck_input(query, candidates, "ko"), key)
        self.assertEqual(resolve_deck_input("사안", candidates, "ko"), "스네이크아이")
        self.assertIsNone(resolve_deck_input("Evil Eye", candidates, "en"))
        self.assertIsNone(resolve_deck_input("呪眼", candidates, "ja"))

    def test_season_names_only_localize_known_modes(self) -> None:
        self.assertEqual(
            mode_display_name("26.08 DC컵", language="en"), "Duelist Cup (Aug 2026)"
        )
        self.assertEqual(
            mode_display_name("26.08 DC컵", language="ja"),
            "デュエリストカップ 2026年8月",
        )
        self.assertEqual(
            mode_display_name("2026 WCQ", language="en"), "WCS 2026 Qualifiers"
        )
        self.assertEqual(mode_display_name("26.08 DC컵", language="ko"), "26.08 DC컵")
        self.assertEqual(
            mode_display_name("26.08 사내 대회", language="ja"), "26.08 사내 대회"
        )
        self.assertEqual(mode_display_name("26.13 DC컵", language="en"), "26.13 DC컵")

    def test_qt_standard_cancel_button_follows_the_app_language(self) -> None:
        standard = QDialogButtonBox.StandardButton.Cancel
        for language, expected in (
            ("ko", "취소"),
            ("en", "Cancel"),
            ("ja", "キャンセル"),
        ):
            with self.subTest(language=language):
                install_translators(self.app, language)
                box = QDialogButtonBox(standard)
                self.assertEqual(box.button(standard).text(), expected)

    def test_language_change_and_reset_apply_at_next_startup(self) -> None:
        with TemporaryDirectory() as directory:
            repo = SettingsRepository(Path(directory) / "settings.json")

            def open_settings() -> SettingsWindow:
                return SettingsWindow(
                    repo,
                    None,
                    None,
                    profile_name="Test",
                    status_text="",
                    registered=False,
                )

            install_translators(self.app, repo.load().ui_language)
            picker = open_settings()
            next(
                button
                for button in picker.findChildren(QPushButton)
                if button.text() == "日本語"
            ).click()
            self.assertEqual(repo.load().ui_language, UiLanguage.JA)
            self.assertEqual(current_ui_language(), UiLanguage.KO)
            self.assertEqual(open_settings().windowTitle(), "설정")

            install_translators(self.app, repo.load().ui_language)
            restarted = open_settings()
            self.assertEqual(restarted.windowTitle(), "設定")
            restarted.reset_to_defaults()
            self.assertEqual(repo.load().ui_language, UiLanguage.KO)
            self.assertEqual(current_ui_language(), UiLanguage.JA)
            self.assertEqual(open_settings().windowTitle(), "設定")
            self.assertIn("ui_language", DEVICE_KEYS)
            self.assertNotIn("ui_language", PREFERENCE_KEYS)

            with (
                patch("mdlogger.app.SettingsRepository", return_value=repo),
                patch.object(QMessageBox, "information") as popup,
            ):
                # Use the saved value, not the currently active one, on a short-circuited launch.
                next(
                    button
                    for button in picker.findChildren(QPushButton)
                    if button.text() == "English"
                ).click()
                _show_startup_problem(
                    self.app,
                    "MDLogger 실행 중",
                    "이 데이터 폴더를 사용하는 앱이 이미 실행 중입니다.",
                )
                self.assertEqual(current_ui_language(), UiLanguage.EN)
                self.assertIn("already running", popup.call_args.args[2])

    def test_error_dialogs_explain_the_failure_without_internal_details(self) -> None:
        install_translators(self.app, UiLanguage.JA)
        with TemporaryDirectory() as directory:
            repo = SettingsRepository(Path(directory) / "settings.json")
            settings = SettingsWindow(
                repo, None, None, profile_name="Test", status_text="", registered=False
            )
            with patch.object(QMessageBox, "warning") as popup:
                settings._show_sync_error(
                    "設定", SettingsSyncError("internal error", kind="network")
                )
                self.assertIn("インターネット接続を確認", popup.call_args.args[2])
                self.assertNotIn("internal error", popup.call_args.args[2])

            dialog = PortableImportDialog(Path(directory) / "games.db")
            field = dialog.findChild(QLineEdit)
            assert field is not None
            field.setText(str(Path(directory) / "sample.mdlogger-export"))
            failure = PortableArchiveError(
                "internal path", kind=PortableArchiveErrorKind.CHECKSUM
            )
            with (
                patch(
                    "mdlogger.ui.portable_import_dialog.import_portable_archive",
                    side_effect=failure,
                ),
                patch.object(QMessageBox, "critical") as popup,
            ):
                dialog._import()
                self.assertIn("整合性を確認できなかった", popup.call_args.args[2])
                self.assertNotIn("internal path", popup.call_args.args[2])

        update = _update_error_message(
            "check",
            UpdateError("internal update url", kind=UpdateErrorKind.SIGNATURE_DATE),
        )
        self.assertIn("日付と時刻を確認", update)
        self.assertNotIn("internal update url", update)

    def test_conflict_labels_do_not_replace_raw_values(self) -> None:
        local = {
            "result": "win",
            "turn_order": "first",
            "my_deck": "스네이크아이",
            "note": "그대로 <note>",
        }
        remote = {
            "result": "lose",
            "turn_order": "second",
            "my_deck": "비공개",
            "note": "원격 메모",
        }
        labels = {
            UiLanguage.KO: ("승", "선공", "스네이크아이"),
            UiLanguage.EN: ("Win", "Going First", "Snake-Eye"),
            UiLanguage.JA: ("勝ち", "先攻", "スネークアイ"),
        }
        for language, expected in labels.items():
            with self.subTest(language=language):
                install_translators(self.app, language)
                dialog = ConflictDialog(SyncConflict(1, "sample", local, remote, None))
                for field, label in zip(
                    ("result", "turn_order", "my_deck"), expected, strict=True
                ):
                    self.assertEqual(dialog._display_value(field, local[field]), label)
                    dialog._choices[field].setCurrentIndex(0)
                dialog._choices["note"].setCurrentIndex(0)
                self.assertEqual(dialog._selected_payload(), local)

                new_local, new_remote = (
                    {**local, "my_deck": "라뷰린스"},
                    {**remote, "my_deck": "기타"},
                )
                dialog.reload_conflict(
                    SyncConflict(1, "sample", new_local, new_remote, None)
                )
                self.assertIn(expected[2], dialog._choices["my_deck"].currentText())
                self.assertEqual(dialog._selected_payload()["my_deck"], "스네이크아이")
                self.assertEqual(dialog._selected_payload()["note"], local["note"])


if __name__ == "__main__":
    unittest.main()
