"""경기 삭제와 마지막 경기 취소의 확인 및 실패 안내."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QMessageBox, QWidget

from ..game_service import GameService, SaveResult
from ..i18n import tr_text


def confirm_deletion(
    parent: QWidget,
    games: GameService,
    title: str,
    question: Callable[[dict], str],
    *,
    game_id: int | None = None,
) -> SaveResult:
    def confirm(row: dict) -> bool:
        return (
            QMessageBox.question(
                parent,
                title,
                question(row),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        )

    result = games.request_delete(confirm, game_id=game_id)
    if result is SaveResult.READ_FAILED:
        message = tr_text("기록을 불러오지 못했습니다. 다시 시도해 주세요.")
    elif result is SaveResult.RETRY:
        message = tr_text("기록을 삭제하지 못했습니다. 다시 시도해 주세요.")
    elif result is SaveResult.CONFLICT:
        message = tr_text(
            "기록이 변경되었습니다. 최신 기록을 확인한 뒤 다시 시도해 주세요."
        )
    else:
        return result
    QMessageBox.warning(parent, title, message)
    return result
