"""한 프로필에서 시작한 충돌 비교 창과 해결 요청의 수명을 관리한다."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QWidget
from shiboken6 import isValid

from ..game_sync.models import ConflictResolutionResult, SyncConflict
from ..i18n import MESSAGE_CATALOG, tr_text
from .account_views import ConflictDialog

if TYPE_CHECKING:
    from ..app_controller import AppController


class ConflictFlow(QObject):
    finished = Signal()

    def __init__(
        self, app: AppController, account: QDialog, parent: QWidget | None
    ) -> None:
        super().__init__()
        self._app = app
        self._profile = app.current_profile
        self._account = account
        self._parent = parent or account
        self._remaining: deque[int] = deque()
        self._dialog: ConflictDialog | None = None
        self._request_id: str | None = None
        self._closed = False

    def start(self) -> None:
        signal = self._app.resolution_finished
        if signal is None or self._profile is None:
            self._finish(close_account=False)
            return
        try:
            conflicts = self._app.list_conflicts()
        except Exception:
            QMessageBox.information(
                self._account,
                tr_text("충돌 조회 실패"),
                tr_text("충돌 정보를 불러오지 못했습니다. 잠시 후 다시 열어 주세요."),
            )
            self._finish(close_account=False)
            return
        # 즉시 끝난 작업도 요청 ID를 받은 뒤 GUI 스레드에서 처리한다.
        signal.connect(self._completed, Qt.ConnectionType.QueuedConnection)
        self._app.profile_closing.connect(self.cancel)
        self._account.destroyed.connect(self.cancel)
        application = QApplication.instance()
        if application is not None:
            application.aboutToQuit.connect(self.cancel)
        self._remaining.extend(item.id for item in conflicts)
        self._account.hide()
        self._open_next(conflicts)

    def _active(self) -> bool:
        return (
            not self._closed
            and self._app.current_profile is self._profile
            and isValid(self._account)
            and isValid(self._parent)
        )

    def _open_next(self, conflicts: list[SyncConflict] | None = None) -> None:
        if not self._active() or not self._remaining:
            self._finish()
            return
        if conflicts is None:
            try:
                conflicts = self._app.list_conflicts()
            except Exception:
                QMessageBox.information(
                    self._parent,
                    tr_text("충돌 조회 실패"),
                    tr_text(
                        "최신 충돌 정보를 불러오지 못했습니다. 잠시 후 다시 열어 주세요."
                    ),
                )
                self._finish()
                return
        latest = {item.id: item for item in conflicts}
        while self._remaining:
            conflict = latest.get(self._remaining.popleft())
            if conflict is not None:
                dialog = ConflictDialog(conflict, self._parent)
                self._dialog = dialog
                dialog.resolution_requested.connect(self._submit)
                dialog.finished.connect(self._dialog_finished)
                dialog.open()
                return
        self._finish()

    @Slot()
    def _submit(self) -> None:
        dialog = self._dialog
        if not self._active():
            self.cancel()
            return
        if dialog is None or self._request_id is not None or dialog.resolution is None:
            return
        current = dialog.conflict
        version = current.remote_payload.get("change_version")
        try:
            self._request_id = self._app.resolve_conflict(
                current.id,
                dialog.resolution,
                dialog.merged_payload,
                expected_remote_version=int(version) if version is not None else None,
                expected_local_revision=current.local_revision,
                comparison=current,
            )
        except Exception:
            dialog.show_error(
                tr_text(
                    "충돌 해결 요청을 시작하지 못했습니다. 잠시 후 다시 시도해 주세요."
                )
            )

    @Slot(object)
    def _completed(self, result: ConflictResolutionResult) -> None:
        if not self._active():
            self.cancel()
            return
        dialog = self._dialog
        if (
            dialog is None
            or self._request_id is None
            or result.request_id != self._request_id
            or result.conflict_id != dialog.conflict.id
        ):
            return
        self._request_id = None
        if result.succeeded:
            dialog.set_busy(False)
            dialog.accept()
        elif result.stale:
            self._reload(dialog, result.conflict)
        else:
            message = (
                tr_text(result.error)
                if result.error and result.error in MESSAGE_CATALOG
                else tr_text("충돌을 해결하지 못했습니다.")
            )
            if result.retryable:
                message += " " + tr_text("잠시 후 다시 적용해 주세요.")
            dialog.show_error(message)

    def _reload(self, dialog: ConflictDialog, current: SyncConflict | None) -> None:
        if current is None or current.id != dialog.conflict.id:
            try:
                current = next(
                    (
                        item
                        for item in self._app.list_conflicts()
                        if item.id == dialog.conflict.id
                    ),
                    None,
                )
            except Exception:
                dialog.show_unavailable(
                    tr_text(
                        "최신 충돌 정보를 불러오지 못했습니다. 창을 닫고 다시 열어 주세요."
                    )
                )
                return
        if current is None:
            dialog.show_unavailable(
                tr_text(
                    "이 충돌은 이미 해결되었거나 더 이상 존재하지 않습니다. 창을 닫아 주세요."
                )
            )
        else:
            dialog.reload_conflict(current)

    @Slot(int)
    def _dialog_finished(self, code: int) -> None:
        dialog, self._dialog = self._dialog, None
        self._request_id = None
        if dialog is not None:
            dialog.deleteLater()
        if code == QDialog.DialogCode.Accepted and self._active():
            QTimer.singleShot(0, self._open_next)
        else:
            self._finish()

    @Slot()
    def cancel(self) -> None:
        if self._closed:
            return
        if self._dialog is not None and isValid(self._dialog):
            self._dialog.set_busy(False)
            self._dialog.reject()
        self._finish()

    def _finish(self, *, close_account: bool = True) -> None:
        if self._closed:
            return
        self._closed = True
        if close_account and isValid(self._account):
            self._account.accept()
        self.finished.emit()
        self.deleteLater()
