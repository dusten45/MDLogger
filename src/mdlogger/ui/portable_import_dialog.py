"""휴대용 아카이브(.mdlogger-export) 가져오기 대화상자.

통계/기록 창의 "휴대용 아카이브 가져오기"로 열린다. 사용자가 내보낸
``.mdlogger-export`` 디렉터리를 선택해 현재 프로필 DB에 원자적으로 가져온다
(``portable.import_portable_archive``). 성공 시 결과(가져온/건너뛴/실패 개수,
재가져오기 여부)를 안내하고 대화상자를 닫으며, 손상·변조·과대·버전 불일치
(``PortableArchiveError``)는 원인을 안내하고 대상 DB를 바꾸지 않은 채
대화상자를 유지한다.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr_text
from ..portable import (
    PortableArchiveError,
    PortableArchiveErrorKind,
    import_portable_archive,
)
from .theme import scaled

_IMPORT_ERROR_MESSAGES = {
    PortableArchiveErrorKind.INVALID_FOLDER: "올바른 아카이브 폴더가 아닙니다. MDLogger에서 내보낸 폴더를 그대로 선택해 주세요.",
    PortableArchiveErrorKind.UNSUPPORTED_VERSION: "이 앱은 해당 아카이브 형식을 지원하지 않습니다. 앱을 최신 버전으로 업데이트하거나 호환되는 버전에서 다시 내보낸 아카이브를 사용해 주세요.",
    PortableArchiveErrorKind.TOO_LARGE: "아카이브의 크기 또는 기록 수가 가져오기 한도를 넘었습니다. 더 작은 아카이브를 사용해 주세요.",
    PortableArchiveErrorKind.CHECKSUM: "아카이브의 무결성을 확인할 수 없어 기록을 가져오지 않았습니다. 변경되지 않은 원본을 사용하거나 다시 내보내 주세요.",
    PortableArchiveErrorKind.READ: "아카이브 파일을 읽지 못했습니다. 폴더와 파일의 읽기 권한을 확인해 주세요.",
}


class PortableImportDialog(QDialog):
    """가져올 휴대용 아카이브를 선택·가져오는 모달 대화상자."""

    def __init__(
        self,
        target_db_path: str | Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr_text("휴대용 아카이브 가져오기"))
        self.setModal(True)
        self.setMinimumWidth(scaled(440))
        self._target_db_path = Path(target_db_path)
        self.already_imported = False
        self.imported_count = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(scaled(24), scaled(24), scaled(24), scaled(24))
        layout.setSpacing(scaled(12))

        title = QLabel(tr_text("가져올 휴대용 아카이브 선택"))
        title.setProperty("role", "title")
        layout.addWidget(title)

        hint = QLabel(
            tr_text(
                "휴대용 아카이브(.mdlogger-export) 폴더를 선택하면 "
                "현재 프로필 DB로 가져옵니다."
            )
            + "\n"
            + tr_text("이미 있는 기록은 건너뛰며 삭제한 기록은 복원하지 않습니다.")
        )
        hint.setWordWrap(True)
        hint.setProperty("tone", "muted")
        layout.addWidget(hint)

        self._path_edit = QLineEdit()
        self._path_edit.setPlaceholderText(tr_text("아카이브 폴더 경로"))
        browse = QPushButton(tr_text("찾아보기"))
        browse.setProperty("role", "secondary")
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.setSpacing(scaled(8))
        row.addWidget(self._path_edit, 1)
        row.addWidget(browse)
        layout.addLayout(row)

        buttons = QHBoxLayout()
        buttons.setSpacing(scaled(8))
        cancel = QPushButton(tr_text("취소"))
        cancel.clicked.connect(self.reject)
        import_btn = QPushButton(tr_text("가져오기"))
        import_btn.setProperty("role", "primary")
        import_btn.clicked.connect(self._import)
        buttons.addStretch(1)
        buttons.addWidget(cancel)
        buttons.addWidget(import_btn)
        layout.addLayout(buttons)
        import_btn.setFocus()

    def _browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, tr_text("아카이브 폴더 선택"))
        if path:
            self._path_edit.setText(path)

    def _import(self) -> None:
        raw = self._path_edit.text().strip()
        if not raw:
            QMessageBox.warning(
                self,
                tr_text("경로 필요"),
                tr_text("휴대용 아카이브 폴더를 선택하세요."),
                QMessageBox.StandardButton.Ok,
            )
            return
        archive_path = Path(raw)
        try:
            result = import_portable_archive(archive_path, self._target_db_path)
        except PortableArchiveError as error:
            self._show_import_error(
                _IMPORT_ERROR_MESSAGES.get(
                    error.kind,
                    "아카이브의 기록 또는 형식이 올바르지 않습니다. 원본 앱에서 다시 내보내 주세요.",
                )
            )
            return
        except Exception:  # noqa: BLE001 - 가져오기 실패를 사용자에게 안내
            self._show_import_error(
                "현재 프로필로 기록을 가져오지 못했습니다. 저장 공간과 데이터 폴더의 접근 권한을 확인한 뒤 다시 시도해 주세요."
            )
            return

        self.already_imported = result.already_imported
        self.imported_count = result.imported_count
        if result.already_imported:
            message = (
                tr_text("이미 가져온 아카이브입니다.")
                + "\n"
                + tr_text("이미 있는 기록은 건너뛰며 삭제한 기록은 복원하지 않습니다.")
            )
        else:
            message = tr_text(
                "가져온 기록: {imported}개\n건너뛴 기록: {skipped}개\n실패한 기록: {failed}개",
                imported=result.imported_count,
                skipped=result.skipped_count,
                failed=result.failed_count,
            )
        QMessageBox.information(
            self, tr_text("가져오기 완료"), message, QMessageBox.StandardButton.Ok
        )
        self.accept()

    def _show_import_error(self, message: str) -> None:
        QMessageBox.critical(
            self,
            tr_text("가져오기 실패"),
            tr_text(message),
            QMessageBox.StandardButton.Ok,
        )
