"""기존 시즌 관리자와 분리된 기록 조회 앱 진입점."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from .admin_records import (
    AdminRecordsClient,
    AdminRecordsConfig,
    AdminRecordsConfigurationError,
)
from .ui.admin_records_window import AdminRecordsWindow
from .ui.icons import application_icon
from .ui.theme import ThemeMode, apply_theme


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("MDLogger 관리자 기록 조회")
    icon = application_icon()
    if icon is not None:
        app.setWindowIcon(icon)
    apply_theme(app, ThemeMode.SYSTEM)

    try:
        config = AdminRecordsConfig.from_environment()
    except AdminRecordsConfigurationError as error:
        QMessageBox.critical(
            None,
            "관리자 기록 조회 앱 설정 필요",
            f"{error}\n\n"
            "프로젝트 루트의 .env 또는 실행 환경에서 MDLOGGER_RECORDS_ADMIN_URL, "
            "MDLOGGER_RECORDS_ADMIN_PUBLISHABLE_KEY, MDLOGGER_RECORDS_ADMIN_ENV를 확인하세요.",
        )
        sys.exit(1)

    client = AdminRecordsClient(config)
    window = AdminRecordsWindow(client)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
