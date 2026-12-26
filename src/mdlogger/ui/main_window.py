"""메인 창: 화면1/화면2 전환(QStackedWidget) + 오늘 전적 + 되돌리기 + 통계 열기."""

from __future__ import annotations

import logging
import sqlite3
from typing import TYPE_CHECKING

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QGuiApplication, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
)

from ..analytics import WINDOWS
from ..app_settings import ScoreInputMode
from ..decks import load_decks
from ..game_service import GameHeader, GameService, SaveResult
from ..game_sync.models import SyncPhase, SyncStatus
from ..i18n import (
    deck_display_name,
    mode_display_name,
    rank_tier_label,
    result_label,
    tr_text,
)
from ..models import GameMode, RankStanding, RecordBase, StandingKind
from ..profiles import ProfileContext, ProfileKind
from .chart_loader import ChartLoader
from .deletion import confirm_deletion
from .detail_view import DetailView
from .focus import restrict_focus_to_pointer
from .result_view import ResultView
from .theme import ThemeController, scaled

if TYPE_CHECKING:
    from ..game_sync.coordinator import SyncCoordinator
    from .stats_window import StatsWindow


def _rank_label(rank: RankStanding) -> str:
    return f"{rank_tier_label(rank.tier)} {rank.division}"


class MainWindow(QMainWindow):
    settings_requested = Signal()

    def __init__(
        self,
        games: GameService,
        decks: list[str],
        profile: ProfileContext | None = None,
        theme: ThemeController | None = None,
    ):
        super().__init__()
        self._games = games
        self._profile = profile
        self._decks = list(decks)
        self._theme = theme
        self._stats: StatsWindow | None = None
        self._closing = False
        self._low_spec = False
        self._can_plot_overview = False
        self._charts = ChartLoader()
        self._charts.finished.connect(self._charts_ready)
        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.timeout.connect(self._prepare_stats)
        self._sync: SyncCoordinator | None = None
        self._sync_status: SyncStatus | None = None
        self._memo_enabled = True
        self._score_input_mode = ScoreInputMode.DELTA
        self._modes: list[GameMode] = []
        self._mode_by_id: dict[str, GameMode] = {}
        self._current_mode_id: str | None = None
        self._startup_height_finalized = False

        self.setWindowTitle("MDLogger")
        self.setMinimumWidth(scaled(380))

        self._stack = QStackedWidget()
        self._result_view = ResultView()
        self._detail_view = DetailView(self._decks)
        self._stack.addWidget(self._result_view)
        self._stack.addWidget(self._detail_view)
        self.setCentralWidget(self._stack)
        self.resize(scaled(420), self._initial_main_window_height())

        # 화면1 시그널
        self._result_view.record_requested.connect(self.show_detail)
        self._result_view.undo_requested.connect(self.on_undo)
        self._result_view.stats_requested.connect(self.open_stats)
        self._result_view.mode_changed.connect(self.on_mode_changed)
        self._result_view.settings_requested.connect(self.settings_requested)
        # 화면2 시그널
        self._detail_view.back_requested.connect(self.show_result)
        self._detail_view.base_check_requested.connect(self._check_record_base)
        self._detail_view.confirmed.connect(self.on_confirm)

        self._load_modes()
        self._refresh_account_status()
        self.refresh_header()
        self.show_result()
        restrict_focus_to_pointer(self)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._startup_height_finalized:
            return

        self._startup_height_finalized = True
        self._schedule_preparation()
        self.resize(self.width(), self._initial_main_window_height())

    @property
    def profile(self) -> ProfileContext | None:
        return self._profile

    @property
    def has_pending_record(self) -> bool:
        """업데이트나 프로필 정리 중 입력 화면을 조용히 버리지 않는다."""
        return self._stack.currentWidget() is self._detail_view

    def set_sync_coordinator(self, coordinator: SyncCoordinator) -> None:
        self._sync = coordinator
        self._sync_status = coordinator.status
        coordinator.status_changed.connect(self.set_sync_status)
        self._refresh_account_status()

    def set_sync_status(self, status: SyncStatus) -> None:
        if self._closing:
            return
        self._sync_status = status
        # 동기화 주기가 끝나면(모드 기준정보는 run_once 끝에 갱신된다) 캐시가
        # 바뀌었는지 확인해 목록을 갱신한다. SYNCING은 주기 시작 전 상태다.
        self._refresh_account_status()
        if status.phase is SyncPhase.SYNCING:
            return
        self._load_modes()
        self._refresh_stats()
        self.refresh_header()

    def request_sync(self, *, retry_failed: bool = False) -> None:
        if self._sync is not None:
            self._sync.request_sync(retry_failed=retry_failed)

    # ----- 화면 전환 -----
    def show_result(self) -> None:
        self._stack.setCurrentWidget(self._result_view)
        self._schedule_preparation()

    def _load_modes(self) -> None:
        """활성 모드 목록을 로드하고 기본/마지막 모드를 결정한다 (spec §6.1)."""
        modes = self._games.active_modes()
        if modes == self._modes and self._current_mode_id is not None:
            return
        self._modes = modes
        self._mode_by_id = {mode.id: mode for mode in modes}
        self._result_view.set_modes(modes)
        if self._current_mode_id not in self._mode_by_id:
            self._current_mode_id = self._games.resolve_default_mode_id(modes)
        if self._current_mode_id is not None:
            self._result_view.set_mode(self._current_mode_id)
        self._result_view.set_record_button_enabled(self._current_mode_id is not None)

    def _current_mode(self) -> GameMode | None:
        if self._current_mode_id is None:
            return None
        return self._mode_by_id.get(self._current_mode_id)

    def on_mode_changed(self, mode_id: str) -> None:
        self._current_mode_id = mode_id

    def show_detail(self) -> None:
        self._idle.stop()
        # decks.json 편집 사항을 매 입력마다 반영
        self._decks = load_decks()
        self._detail_view.form.set_decks(self._decks)
        mode = self._current_mode()
        if mode is None:
            return
        try:
            deck, base = self._games.record_defaults(mode)
        except (sqlite3.Error, OSError, ValueError):
            QMessageBox.warning(
                self,
                tr_text("기록"),
                tr_text("기록을 불러오지 못했습니다. 다시 시도해 주세요."),
            )
            return
        self._detail_view.start_record(deck, base)
        self._stack.setCurrentWidget(self._detail_view)

    def _initial_main_window_height(self) -> int:
        screen = self.screen() or QGuiApplication.primaryScreen()
        detail_height = max(scaled(680), self._detail_view.preferred_height())
        if screen is None:
            return detail_height

        frame_height = max(0, self.frameGeometry().height() - self.height())
        available_height = max(1, screen.availableGeometry().height() - frame_height)
        return min(detail_height, available_height)

    # ----- 동작 -----
    def _check_record_base(self, base: RecordBase) -> None:
        """직전 경기 변경으로 이전 점수에서만 검증이 실패한 경우를 복구한다."""
        if self._closing or not self.has_pending_record:
            return
        try:
            _, latest = self._games.record_defaults(base.mode)
        except (sqlite3.Error, OSError, ValueError):
            self._detail_view.show_save_error(
                tr_text("기록을 불러오지 못했습니다. 다시 시도해 주세요.")
            )
            return
        if latest != base:
            self._detail_view.review_base(latest)

    def on_confirm(self, base: RecordBase, values: dict) -> None:
        if self._closing or not self.has_pending_record:
            return
        result = self._games.record_game(base, values)
        if isinstance(result, RecordBase):
            self._detail_view.review_base(result)
            return
        if result is SaveResult.MODE_UNAVAILABLE:
            self._detail_view.show_save_error(
                tr_text("이 모드는 더 이상 기록할 수 없습니다. 모드를 다시 선택하세요.")
            )
            try:
                self._load_modes()
                self.refresh_header()
            except (sqlite3.Error, OSError, ValueError):
                logging.exception("Failed to refresh unavailable modes")
            return
        if result not in (SaveResult.SAVED, SaveResult.SAVED_WITHOUT_LAST_MODE):
            self._detail_view.show_save_error()
            return
        # 저장 완료 후 동기화나 조회가 실패해도 이전 입력을 다시 제출하지 않는다.
        self.show_result()
        self._after_write(refresh_stats=True)
        if result is SaveResult.SAVED_WITHOUT_LAST_MODE:
            QMessageBox.warning(
                self,
                tr_text("저장"),
                tr_text("기록은 저장했지만 마지막 모드를 기억하지 못했습니다."),
            )

    def _after_write(self, *, refresh_stats: bool = False) -> None:
        if self._closing:
            return
        failed = False
        actions = [self.request_sync, self.refresh_header]
        if refresh_stats:
            actions.append(self._refresh_stats)
        for action in actions:
            try:
                action()
            except (sqlite3.Error, OSError, RuntimeError, ValueError):
                failed = True
                logging.exception("Failed to update the profile after a write")
        if failed:
            QMessageBox.warning(
                self,
                tr_text("저장"),
                tr_text(
                    "변경 사항은 저장했습니다. 동기화 상태와 기록 목록을 다시 확인해 주세요."
                ),
            )

    def on_undo(self) -> None:
        if self._closing:
            return
        result = confirm_deletion(
            self,
            self._games,
            tr_text("마지막 기록 취소"),
            lambda row: tr_text(
                "가장 최근 기록을 삭제할까요?\n\n{summary}",
                summary=self._record_summary(row),
            ),
        )
        if result is SaveResult.SAVED:
            self._after_write(refresh_stats=True)
        elif result is SaveResult.CONFLICT and not self._closing:
            self._refresh_stats()
            try:
                self.refresh_header()
            except (sqlite3.Error, OSError, ValueError):
                logging.exception("Failed to refresh the header after a conflict")

    def _record_summary(self, row) -> str:
        """모드별 확인 요약 (spec §6.3: 점수전=점수, 랭크전=골드 3 → 골드 2, 레이팅=rating)."""
        kind = row["standing_kind"]
        result = result_label(row["result"], default=str(row["result"] or ""))
        opp_deck = deck_display_name(row["opp_deck"], themes=self._decks)
        if kind == StandingKind.RANK.value:
            before = (
                RankStanding(row["rank_tier_before"], int(row["rank_division_before"]))
                if row["rank_tier_before"] and row["rank_division_before"] is not None
                else None
            )
            after = (
                RankStanding(row["rank_tier_after"], int(row["rank_division_after"]))
                if row["rank_tier_after"] and row["rank_division_after"] is not None
                else None
            )
            if before is not None and after is not None:
                if before == after:
                    standing = tr_text("{after} 유지", after=_rank_label(after))
                else:
                    standing = f"{_rank_label(before)} → {_rank_label(after)}"
            else:
                standing = tr_text("랭크")
            return f"{result} · {opp_deck} · {standing}"
        if kind == StandingKind.RATING.value:
            rating = row["rating_after"] if row["rating_after"] is not None else "—"
            rating_text = tr_text("레이팅 {rating}", rating=rating)
            return f"{result} · {opp_deck} · {rating_text}"
        score = row["event_points_after"]
        score_text = tr_text("{score}점", score=score) if score is not None else "—"
        return f"{result} · {opp_deck} · {score_text}"

    def set_low_spec_mode(self, enabled: bool) -> None:
        self._low_spec = enabled
        if enabled:
            self._idle.stop()
        else:
            self._schedule_preparation()

    def _schedule_preparation(self) -> None:
        if (
            self._stats is None
            and self.isVisible()
            and self._can_plot_overview
            and not self._low_spec
        ):
            self._idle.start(100 if self._charts.ready else 350)

    def _charts_ready(self) -> None:
        if self._charts.ready:
            self._schedule_preparation()

    def _prepare_stats(self) -> None:
        # Yield between the module import, the overview and the chart. Never
        # prepare hidden tabs or build widgets while a record is being entered.
        if (
            self._closing
            or self._low_spec
            or not self.isVisible()
            or not self._can_plot_overview
            or self.has_pending_record
            or QApplication.activeModalWidget() is not None
        ):
            return
        if not self._charts.ready:
            self._charts.prepare()
        elif self._stats is None:
            self._stats = self._create_stats()
            self._idle.start(100)
        else:
            self._stats.prepare_overview()

    def _create_stats(self) -> StatsWindow:
        from .stats_window import StatsWindow

        stats = StatsWindow(
            self._games,
            self._decks,
            theme=self._theme,
            profile=self._profile,
            charts=self._charts,
        )
        stats.set_memo_enabled(self._memo_enabled)
        stats.data_changed.connect(self._after_write)
        return stats

    def open_stats(self) -> None:
        self._idle.stop()
        self._decks = load_decks()
        if self._stats is None:
            self._stats = self._create_stats()
        else:
            self._stats.set_decks(self._decks)
            self._stats.refresh()
        self._stats.show()
        self._stats.raise_()
        self._stats.activateWindow()

    def set_memo_enabled(self, enabled: bool) -> None:
        """메모 표시 여부를 상세 폼과 통계 표에 적용한다 (P8, spec §5.4)."""
        self._memo_enabled = enabled
        self._detail_view.form.set_memo_enabled(enabled)
        if self._stats is not None:
            self._stats.set_memo_enabled(enabled)

    def set_score_input_mode(self, mode: ScoreInputMode) -> None:
        """점수/레이팅 입력 방식을 상세 폼에 적용한다 (spec §4.6)."""
        self._score_input_mode = mode
        self._detail_view.form.set_score_input_mode(mode)

    def close_profile_windows(self) -> None:
        """프로필 전환 전에 이 범위의 보조 창과 메인 창을 닫고 삭제를 예약한다.

        deleteLater로 예약해 프로필 전환마다 닫힌 창이 GameService 참조를 들고
        누적되지 않게 한다(P1-10).
        """
        self._closing = True
        self._idle.stop()
        if self._stats is not None:
            self._stats.close()
            self._stats.deleteLater()
            self._stats = None
        self.close()
        self.deleteLater()

    # ----- 헤더/통계 갱신 -----
    def _refresh_account_status(self) -> None:
        if self._profile is not None:
            local_suffix = f" · {tr_text('로컬 저장')}"
            if self._profile.kind is ProfileKind.GUEST:
                account_status = tr_text("게스트 · 로컬 저장")
            else:
                state_label = tr_text(
                    {
                        "authenticated": "인증됨",
                        "offline": "오프라인",
                        "reauth_required": "재로그인 필요",
                        "credential_unavailable": "보안 저장소 확인 필요",
                    }.get(self._profile.session_state, "로컬 사용")
                )
                account_status = tr_text(
                    "{display_name} · {state_label} · 로컬 저장",
                    display_name=self._profile.display_name,
                    state_label=state_label,
                )
            if self._sync_status is not None:
                account_status = (
                    f"{account_status.removesuffix(local_suffix)} · "
                    f"{self._sync_status.display_text}"
                )
            self._result_view.set_account_status(account_status)

    def refresh_header(self) -> None:
        header = self._games.header(self._modes)
        self._result_view.set_today_record(*header.today)
        self._can_plot_overview = header.count >= min(WINDOWS)
        self._result_view.set_undo_enabled(header.count > 0)
        self._schedule_preparation()
        self._result_view.set_mode_status(self._mode_status_text(header))

    @staticmethod
    def _mode_status_text(header: GameHeader) -> str:
        parts = []
        for mode, value in header.standings:
            if value is not None:
                label = (
                    _rank_label(value)
                    if isinstance(value, RankStanding)
                    else str(value)
                )
                parts.append(f"{mode_display_name(mode.display_name)} {label}")
        return "  ·  ".join(parts)

    def _refresh_stats(self) -> None:
        if self._stats is not None and self._stats.isVisible():
            self._stats.refresh()
