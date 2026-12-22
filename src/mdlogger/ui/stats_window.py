"""Statistics and record management for the current local profile."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtCore import (
    QModelIndex,
    QPersistentModelIndex,
    QSignalBlocker,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..enums import (
    RANK_TIER_INDEX,
    rank_tiers_for_language,
)
from ..game_service import GameService
from ..i18n import (
    deck_display_name,
    end_reason_label,
    mode_display_name,
    rank_tier_label,
    result_label,
    tr_text,
    turn_order_label,
)
from ..models import StandingKind
from ..paths import DB_PATH
from ..portable import PortableArchiveError, PortableArchiveErrorKind
from ..profiles import ProfileContext, ProfileKind
from .analysis_panels import DeckPanel, OverviewPanel, SeasonPanel
from .edit_dialog import EditDialog
from .portable_import_dialog import PortableImportDialog
from .theme import (
    LIGHT_COLORS,
    METRICS,
    FontRole,
    ThemeController,
    current_colors,
    font_for_role,
    scaled,
    set_style_property,
)
from .widgets import FlowLayout

# 시계열이 이보다 적으면 추세를 과장하는 선 그래프 대신 현재 값 안내 (§9.3).
_PLOT_MIN_POINTS = 4


class _ScaledPlotWidget(pg.PlotWidget):
    """앱 UI 배율에 맞는 pyqtgraph 기본 크기 힌트를 제공한다."""

    def sizeHint(self) -> QSize:
        return QSize(scaled(600), scaled(480))

    def minimumSizeHint(self) -> QSize:
        return QSize(scaled(600), scaled(480))


def _cell(text: str, *, center: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if center:
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    item.setToolTip(text)
    return item


def _make_table(headers: list[str]) -> QTableWidget:
    """공통 테이블: 행 선택, 그리드 없음, 교차 배경, 충분한 행 높이(§9.4)."""
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setDefaultSectionSize(METRICS.control_height_small)
    return table


def _install_elide(table: QTableWidget) -> None:
    """긴 셀은 `…`로 elide하고 전체 값은 tooltip으로 제공한다 (§9.4)."""
    table.setItemDelegate(_ElideDelegate(table))


class _ElideDelegate(QStyledItemDelegate):
    """셀 텍스트를 열 너비에 맞게 elide해 그리드 없이도 긴 덱/메모가 잘리지 않게 한다."""

    def __init__(self, parent=None):
        super().__init__(parent)

    def paint(
        self,
        painter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        if not index.isValid():
            return
        text = index.data(Qt.ItemDataRole.DisplayRole)
        if text is None:
            super().paint(painter, option, index)
            return
        text = str(text)
        metrics = painter.fontMetrics()
        rect = option.rect
        elided = metrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
        # 표시 텍스트만 elide하고, 편집/선택 상태는 기본 구현을 유지한다
        option_clone = QStyleOptionViewItem(option)
        option_clone.text = elided
        super().paint(painter, option_clone, index)


class StatsWindow(QWidget):
    data_changed = Signal()  # 편집/삭제로 데이터가 바뀜(메인 헤더 갱신용)
    records_imported = Signal()  # 휴대용 아카이브 가져오기 완료(즉시 동기화 트리거용)

    def __init__(
        self,
        games: GameService,
        decks: list[str],
        theme: ThemeController | None = None,
        profile: ProfileContext | None = None,
    ):
        super().__init__()
        self._games = games
        self._decks = decks
        self._theme = theme
        self._profile = profile
        self._colors = LIGHT_COLORS

        app = QApplication.instance()
        self._app: QApplication | None = app if isinstance(app, QApplication) else None

        self.setWindowTitle(tr_text("통계 / 기록"))
        self.resize(scaled(760), scaled(600))
        self.setMinimumWidth(scaled(360))

        self._modes = self._games.get_play_modes()
        self._mode_id: str | None = None  # None = 전체
        self._mode_name_by_ctx = {
            str(m["play_context_id"]): str(m["display_name"]) for m in self._modes
        }

        outer = QVBoxLayout(self)
        outer.setContentsMargins(
            METRICS.space_2, METRICS.space_2, METRICS.space_2, METRICS.space_2
        )

        self._mode_bar = QWidget()
        filter_row = QHBoxLayout(self._mode_bar)
        filter_row.setContentsMargins(0, 0, 0, 0)
        self._mode_filter = QComboBox()
        self._mode_filter.setAccessibleName(tr_text("모드 필터"))
        self._mode_filter.currentIndexChanged.connect(self._on_mode_filter)
        filter_row.addWidget(QLabel(tr_text("모드")))
        filter_row.addWidget(self._mode_filter, 1)
        outer.addWidget(self._mode_bar)
        self._retry = QPushButton(
            tr_text("통계를 불러오지 못했습니다.") + " · " + tr_text("다시 시도")
        )
        self._retry.clicked.connect(self.refresh)
        self._retry.hide()
        outer.addWidget(self._retry)

        self._tabs = QTabWidget()
        self._stats_tab = self._build_stats_tab()
        self._records_tab = self._build_records_tab()
        self._tabs.addTab(self._stats_tab, tr_text("통계"))
        self._tabs.addTab(self._records_tab, tr_text("기록 관리"))
        outer.addWidget(self._tabs)
        self._tabs.currentChanged.connect(self.refresh)
        self._subtabs.currentChanged.connect(self.refresh)
        self._seasons.changed.connect(self.refresh)

        # 시스템 테마가 바뀌면 pyqtgraph도 함께 갱신한다.
        if self._app is not None:
            self._app.styleHints().colorSchemeChanged.connect(self._apply_theme)
        # 앱 내부에서 테마 모드를 직접 바꿔도(ThemeController.set_mode) 그래프에 반영한다.
        if self._theme is not None:
            self._theme.theme_changed.connect(self._apply_theme)

        self._apply_theme()
        self.refresh()

    # ===== 통계 탭 =====
    def _build_stats_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(METRICS.space_3)

        self._subtabs = QTabWidget()
        self._overview = OverviewPanel(self._build_chart_panel())
        self._deck_panel = DeckPanel(self._decks)
        self._seasons = SeasonPanel()
        for panel, title in (
            (self._overview, "종합 분석"),
            (self._deck_panel, "덱 분석"),
            (self._seasons, "시즌 비교"),
        ):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setWidget(panel)
            self._subtabs.addTab(scroll, tr_text(title))
        v.addWidget(self._subtabs, 1)
        help_text = QLabel(
            tr_text(
                "조건이 비슷한 경기를 독립적으로 치른다고 가정해 승률을 추정한 범위입니다. 상대나 덱 구성이 바뀌면 실제 승률도 달라질 수 있습니다."
            )
        )
        help_text.setWordWrap(True)
        set_style_property(help_text, "tone", "muted")
        v.addWidget(help_text)

        # 내보내기 / 가져오기
        # 버튼 4개를 FlowLayout에 두어 좁은 폭(380px)이나 글자 확대 시에도
        # 줄바꿈되어 가로 넘침이 생기지 않게 한다(spec §7.3).
        ex = FlowLayout(spacing=METRICS.space_2)
        csv_btn = QPushButton(tr_text("전체 기록 CSV 내보내기"))
        xlsx_btn = QPushButton(tr_text("전체 기록 XLSX 내보내기"))
        portable_export_btn = QPushButton(tr_text("휴대용 아카이브 내보내기"))
        portable_import_btn = QPushButton(tr_text("휴대용 아카이브 가져오기"))
        for btn in (csv_btn, xlsx_btn, portable_export_btn, portable_import_btn):
            set_style_property(btn, "role", "secondary")
        csv_btn.clicked.connect(self._export_csv)
        xlsx_btn.clicked.connect(self._export_xlsx)
        portable_export_btn.clicked.connect(self._export_portable_archive)
        portable_import_btn.clicked.connect(self._import_portable)
        for btn in (csv_btn, xlsx_btn, portable_export_btn, portable_import_btn):
            ex.addWidget(btn)
        v.addLayout(ex)

        return w

    def _build_chart_panel(self) -> QWidget:
        panel = QFrame()
        panel.setFrameShape(QFrame.Shape.NoFrame)
        set_style_property(panel, "surface", "card")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            METRICS.space_3, METRICS.space_3, METRICS.space_3, METRICS.space_3
        )
        layout.setSpacing(METRICS.space_2)

        self._chart_title = QLabel(tr_text("점수 시계열"))
        set_style_property(self._chart_title, "role", "section")
        self._chart_title.setFont(
            font_for_role(self._chart_title.font(), FontRole.SECTION)
        )
        layout.addWidget(self._chart_title)

        # 0: 그래프 / 1: 데이터 적음 안내 / 2: 빈 상태
        self._plot_stack = QStackedWidget()
        self._plot = _ScaledPlotWidget(axisItems={"bottom": pg.DateAxisItem()})
        self._plot.setMinimumHeight(scaled(200))
        self._plot_stack.addWidget(self._plot)

        self._sparse_label = QLabel("")
        self._sparse_label.setWordWrap(True)
        self._sparse_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_style_property(self._sparse_label, "tone", "muted")
        self._plot_stack.addWidget(self._sparse_label)

        self._empty_label = QLabel(
            tr_text(
                "아직 기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 추세가 표시됩니다."
            )
        )
        self._empty_label.setWordWrap(True)
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_style_property(self._empty_label, "tone", "muted")
        self._plot_stack.addWidget(self._empty_label)

        layout.addWidget(self._plot_stack, 1)
        return panel

    # ===== 기록 관리 탭 =====
    def _build_records_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(METRICS.space_2)

        headers = [
            "ID",
            tr_text("시각"),
            tr_text("결과"),
            tr_text("모드"),
            tr_text("선/후공"),
            tr_text("내 덱"),
            tr_text("상대 덱"),
            tr_text("턴"),
            tr_text("종료"),
            tr_text("상태"),
            tr_text("메모"),
        ]
        self._rtable = _make_table(headers)
        # 기록 테이블은 선택된 행의 current-cell 경계를 뚜렷하게 보여준다(§9.4).
        self._rtable.setProperty("statsTable", True)
        self._rtable.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._rtable.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        rhead = self._rtable.horizontalHeader()
        rhead.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        rhead.setSectionResizeMode(10, QHeaderView.ResizeMode.Stretch)  # 메모 늘림
        # 긴 덱 이름은 열을 무한히 넓히지 않고 최대 폭에서 elide + tooltip으로 처리(§9.4)
        rhead.setMaximumSectionSize(scaled(280))
        self._rtable.doubleClicked.connect(self._edit_selected)
        self._rtable.itemSelectionChanged.connect(self._update_record_actions)
        _install_elide(self._rtable)

        self._records_empty = QLabel(
            tr_text(
                "기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 여기에 표시됩니다."
            )
        )
        self._records_empty.setWordWrap(True)
        self._records_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_style_property(self._records_empty, "tone", "muted")

        self._records_stack = QStackedWidget()
        self._records_stack.addWidget(self._rtable)
        self._records_stack.addWidget(self._records_empty)
        v.addWidget(self._records_stack, 1)

        b = QHBoxLayout()
        self._edit_btn = QPushButton(tr_text("편집"))
        self._del_btn = QPushButton(tr_text("삭제"))
        self._refresh_btn = QPushButton(tr_text("새로고침"))
        set_style_property(self._edit_btn, "role", "secondary")
        set_style_property(self._del_btn, "role", "danger")
        set_style_property(self._refresh_btn, "role", "ghost")
        self._edit_btn.clicked.connect(self._edit_selected)
        self._del_btn.clicked.connect(self._delete_selected)
        self._refresh_btn.clicked.connect(self.refresh)
        self._edit_btn.setEnabled(False)
        self._del_btn.setEnabled(False)
        self._edit_btn.setToolTip(tr_text("편집할 기록을 먼저 선택하세요"))
        self._del_btn.setToolTip(tr_text("삭제할 기록을 먼저 선택하세요"))
        b.addWidget(self._edit_btn)
        b.addWidget(self._del_btn)
        b.addStretch(1)
        b.addWidget(self._refresh_btn)
        v.addLayout(b)

        return w

    # ===== 테마 동기화 =====
    def _apply_theme(self) -> None:
        """pyqtgraph 배경·축·격자 색상을 현재 테마 토큰으로 맞춘다 (§9.3).

        `DateAxisItem`에는 `axis.setGrid()`를 쓰면 재배치 시 크래시가 나므로
        `showGrid` + 축 펜 색으로 격자를 그림한다.
        """
        self._colors = current_colors(self._app)
        self._plot.setBackground(self._colors.surface)
        plot_item = self._plot.getPlotItem()
        for name in ("left", "bottom"):
            axis = plot_item.getAxis(name)
            axis.setPen(pg.mkPen(self._colors.chart_grid))
            axis.setTextPen(pg.mkPen(self._colors.chart_axis))
        self._plot.setLabel("left", tr_text("누적 점수"), color=self._colors.chart_axis)
        self._plot.showGrid(x=True, y=True, alpha=0.5)
        self._overview.apply_theme()
        if self._overview.data and self._subtabs.currentIndex() == 0:
            self._refresh_plot()

    def refresh(self) -> None:
        records = self._tabs.currentIndex() == 1
        view = self._subtabs.currentIndex()
        self._mode_bar.setVisible(records or view != 2)
        try:
            self._modes = self._games.get_play_modes()
            self._mode_name_by_ctx = {
                m["play_context_id"]: m["display_name"] for m in self._modes
            }
            with QSignalBlocker(self._mode_filter):
                self._mode_filter.clear()
                self._mode_filter.addItem(tr_text("전체"), None)
                for mode in self._modes:
                    if mode["play_context_id"]:
                        self._mode_filter.addItem(
                            mode_display_name(mode["display_name"]), mode["id"]
                        )
                self._mode_filter.setCurrentIndex(
                    self._mode_filter.findData(self._mode_id) if self._mode_id else 0
                )
            if (
                (records or view != 2)
                and self._mode_id
                and self._mode_filter.currentIndex() < 0
            ):
                raise ValueError("Missing mode")
            if records:
                self._refresh_records()
            elif view == 0:
                self._overview.display(
                    self._games.get_analysis("overview", self._mode_id), self._mode_id
                )
                self._refresh_plot()
            elif view == 1:
                self._deck_panel.display(
                    self._games.get_analysis("decks", self._mode_id)
                )
            else:
                available = self._games.get_analysis("seasons")["available"]
                pair = self._seasons.select(available)
                if pair:
                    self._seasons.display(self._games.get_analysis("seasons", *pair))
        except (sqlite3.Error, ValueError):
            self._retry.show()
            if not records:
                self._subtabs.currentWidget().hide()
            else:
                self._rtable.clearContents()
                self._rtable.setRowCount(0)
            return
        self._retry.hide()
        if not records:
            self._subtabs.currentWidget().show()

    def set_memo_enabled(self, enabled: bool) -> None:
        """기록 표의 메모 열 표시 여부 (P8, spec §5.4).

        비활성화하면 메모 열을 숨긴다. 기존 메모 데이터는 삭제하지 않는다.
        """
        self._rtable.setColumnHidden(10, not enabled)

    def _on_mode_filter(self) -> None:
        self._mode_id = self._mode_filter.currentData()
        self.refresh()

    def _selected_mode(self):
        if self._mode_id is None:
            return None
        for mode in self._modes:
            if mode["id"] == self._mode_id:
                return mode
        return None

    def _refresh_plot(self) -> None:
        colors = self._colors
        self._plot.clear()
        mode = self._selected_mode()
        if mode is None or not self._overview.data:
            return
        kind = mode["standing_kind"]
        rows = [
            row for row in self._overview.data["series"] if row["standing_kind"] == kind
        ]
        self._plot.getPlotItem().getAxis("left").setTicks(None)
        if kind == "rank":
            self._chart_title.setText(tr_text("랭크 진행"))
            self._plot.setLabel("left", tr_text("랭크"), color=colors.chart_axis)
            self._set_rank_axis_ticks()
            self._render_series(rows, "rank")
        elif kind == "rating":
            self._chart_title.setText(tr_text("레이팅 추이"))
            self._plot.setLabel("left", tr_text("레이팅"), color=colors.chart_axis)
            self._render_series(
                [r for r in rows if r["rating_after"] is not None], "rating"
            )
        else:
            self._chart_title.setText(tr_text("누적 점수"))
            self._plot.setLabel("left", tr_text("누적 점수"), color=colors.chart_axis)
            self._render_series(
                [r for r in rows if r["event_points_after"] is not None], "score"
            )

    def _set_rank_axis_ticks(self) -> None:
        """랭크 그래프 Y축 tick을 사람이 읽는 티어 이름으로 설정한다(spec §5.5)."""
        axis = self._plot.getAxis("left")
        ticks = [
            (index * 10, label)
            for index, (_, label) in enumerate(rank_tiers_for_language())
        ]
        axis.setTicks([ticks])

    def _render_series(self, rows, kind: str) -> None:
        """모드별 시계열을 그린다. 승/패는 색상 외 marker 모양으로 구분한다(§9.3)."""
        colors = self._colors
        xs: list[float] = []
        ys: list[float] = []
        brushes = []
        symbols = []
        tips: list[tuple[str, str]] = []
        for row in rows:
            try:
                ts = datetime.fromisoformat(row["played_at"]).timestamp()
            except (TypeError, ValueError):
                continue
            if kind == "rank":
                tier = row["rank_tier_after"]
                division = row["rank_division_after"]
                if tier is None or division is None:
                    continue
                y = RANK_TIER_INDEX[tier] * 10 - int(division)
                value_text = f"{rank_tier_label(tier)} {division}"
            elif kind == "rating":
                y = row["rating_after"] or 0
                value_text = tr_text("레이팅 {rating}", rating=f"{y:,}")
            else:
                y = row["event_points_after"] or 0
                value_text = tr_text("점수 {score}", score=f"{y:,}")
            xs.append(ts)
            ys.append(float(y))
            is_win = row["result"] == "win"
            brushes.append(pg.mkBrush(colors.success if is_win else colors.danger))
            symbols.append("o" if is_win else "x")
            tips.append((row["played_at"] or "", value_text))

        if not xs:
            self._plot_stack.setCurrentWidget(self._empty_label)
            return

        if len(xs) < _PLOT_MIN_POINTS:
            self._sparse_label.setText(
                tr_text(
                    "기록이 {count}개뿐이라 추세를 표시하지 않습니다.\n최근 {latest}",
                    count=len(xs),
                    latest=tips[-1][1],
                )
            )
            self._plot_stack.setCurrentWidget(self._sparse_label)
            return

        def _tip(x: float, y: float, data: tuple[str, str] | None) -> str:
            # hover 시 정확한 값/시각을 tooltip으로 제공한다 (§9.3)
            if data is None:
                return ""
            when, value = data
            return f"{when}\n{value}" if when else value

        self._plot_stack.setCurrentWidget(self._plot)
        if kind == "rank":
            self._plot.plot(
                xs,
                ys,
                stepMode="right",
                pen=pg.mkPen(colors.chart_primary, width=scaled(2)),
            )
        else:
            self._plot.plot(xs, ys, pen=pg.mkPen(colors.chart_primary, width=scaled(2)))
        scatter = pg.ScatterPlotItem(
            x=xs,
            y=ys,
            brush=brushes,
            symbol=symbols,
            pen=pg.mkPen(colors.surface),
            size=scaled(11),
            hoverable=True,
            tip=_tip,
            data=tips,
        )
        self._plot.addItem(scatter)

    def _mode_badge(self, row) -> str:
        """기록 행의 모드 배지 (spec §6.5)."""
        name = self._mode_name_by_ctx.get(row["play_context_id"])
        if name is not None:
            return mode_display_name(name)
        kind = row["standing_kind"]
        if kind == StandingKind.RANK.value:
            return tr_text("랭크")
        if kind == StandingKind.RATING.value:
            return tr_text("레이팅")
        return tr_text("점수")

    def _record_state(self, row) -> str:
        """기록 행의 상태 변화 표시 (spec §6.5)."""
        kind = row["standing_kind"]
        if kind == StandingKind.RANK.value:
            before_tier = row["rank_tier_before"]
            before_div = row["rank_division_before"]
            after_tier = row["rank_tier_after"]
            after_div = row["rank_division_after"]
            if (
                before_tier
                and before_div is not None
                and after_tier
                and after_div is not None
            ):
                b = f"{rank_tier_label(before_tier)} {before_div}"
                a = f"{rank_tier_label(after_tier)} {after_div}"
                return f"{b} → {a}" if b != a else tr_text("{after} 유지", after=a)
            return tr_text("랭크")
        if kind == StandingKind.RATING.value:
            after = row["rating_after"]
            return (
                tr_text("레이팅 {rating}", rating=after)
                if after is not None
                else tr_text("레이팅")
            )
        after = row["event_points_after"]
        before = row["event_points_before"]
        if after is None:
            return tr_text("점수")
        if before is not None:
            return f"{after} ({after - before:+,})"
        return str(after)

    def _refresh_records(self) -> None:
        games = self._games.get_all_games()
        mode = self._selected_mode()
        if mode is not None:
            ctx = mode["play_context_id"]
            games = [g for g in games if g["play_context_id"] == ctx]
        # 스크롤한 상태에서 셀마다 열 너비를 재계산하지 않고 갱신 후 한 번만 맞춘다.
        self._rtable.setUpdatesEnabled(False)
        try:
            self._populate_records(games)
            self._rtable.resizeColumnsToContents()
        finally:
            self._rtable.setUpdatesEnabled(True)
        self._records_stack.setCurrentIndex(1 if not games else 0)
        self._update_record_actions()

    def _populate_records(self, games: list[sqlite3.Row]) -> None:
        self._rtable.setRowCount(len(games))
        for i, g in enumerate(games):
            id_item = _cell(str(g["id"]), center=True)
            id_item.setData(Qt.ItemDataRole.UserRole, int(g["id"]))
            self._rtable.setItem(i, 0, id_item)
            self._rtable.setItem(i, 1, _cell(g["played_at"] or ""))
            self._rtable.setItem(i, 2, _cell(result_label(g["result"]), center=True))
            self._rtable.setItem(i, 3, _cell(self._mode_badge(g), center=True))
            self._rtable.setItem(
                i, 4, _cell(turn_order_label(g["turn_order"]), center=True)
            )
            self._rtable.setItem(i, 5, _cell(deck_display_name(g["my_deck"] or "")))
            self._rtable.setItem(i, 6, _cell(deck_display_name(g["opp_deck"] or "")))
            self._rtable.setItem(i, 7, _cell(str(g["turns"]), center=True))
            self._rtable.setItem(
                i, 8, _cell(end_reason_label(g["end_reason"]), center=True)
            )
            self._rtable.setItem(i, 9, _cell(self._record_state(g), center=True))
            self._rtable.setItem(i, 10, _cell(g["note"] or ""))

    # ===== 편집 / 삭제 =====
    def _selected_id(self) -> int | None:
        row = self._rtable.currentRow()
        if row < 0:
            return None
        item = self._rtable.item(row, 0)
        return int(item.data(Qt.ItemDataRole.UserRole)) if item is not None else None

    def _update_record_actions(self) -> None:
        has_selection = self._selected_id() is not None
        self._edit_btn.setEnabled(has_selection)
        self._del_btn.setEnabled(has_selection)

    def _edit_selected(self, *_args) -> None:
        gid = self._selected_id()
        if gid is None:
            QMessageBox.information(
                self, tr_text("편집"), tr_text("편집할 행을 먼저 선택하세요.")
            )
            return
        row = self._games.get_game(gid)
        if row is None:
            return
        dlg = EditDialog(self._games, self._decks, row, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.refresh()
            self.data_changed.emit()

    def _delete_selected(self) -> None:
        gid = self._selected_id()
        if gid is None:
            QMessageBox.information(
                self, tr_text("삭제"), tr_text("삭제할 행을 먼저 선택하세요.")
            )
            return
        row = self._games.get_game(gid)
        if row is None:
            return
        summary = (
            f"{result_label(row['result'], default=str(row['result'] or ''))} · "
            f"{deck_display_name(row['opp_deck'])} · {row['played_at']}"
        )
        reply = QMessageBox.question(
            self,
            tr_text("기록 삭제"),
            tr_text("다음 기록을 삭제할까요?\n\n{summary}", summary=summary),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,  # 기본 포커스가 삭제(Yes)에 놓이지 않게
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._games.delete_game(gid)
            self.refresh()
            self.data_changed.emit()

    # ===== 내보내기 =====
    def _export(self, label: str, filename: str, filter_: str, export_fn) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, tr_text("{label}로 내보내기", label=label), filename, filter_
        )
        if not path:
            return
        try:
            export_fn(path)
        except Exception as exc:  # noqa: BLE001 - 내보내기 실패를 사용자에게 안내
            QMessageBox.critical(
                self,
                tr_text("{label} 내보내기 실패", label=label),
                tr_text("파일을 저장하지 못했습니다.\n\n{exc}", exc=exc),
                QMessageBox.StandardButton.Ok,
            )
            return
        QMessageBox.information(
            self,
            tr_text("내보내기"),
            tr_text("{label} 저장 완료:\n{path}", label=label, path=path),
        )

    def _export_csv(self) -> None:
        self._export("CSV", "games.csv", "CSV (*.csv)", self._games.export_csv)

    def _export_xlsx(self) -> None:
        self._export("XLSX", "games.xlsx", "Excel (*.xlsx)", self._games.export_xlsx)

    def _export_portable_archive(self) -> None:
        """휴대용 아카이브(.mdlogger-export) 디렉터리를 선택 대상에 생성한다.

        대상은 파일이 아니라 디렉터리이므로 부모 폴더를 고르고 폴더 이름을
        입력받아 조합한다. `export_portable_archive`는 이미 존재하면 오류를
        던지므로, 그 오류를 포함한 실패는 안내로 처리하고 예외를 전파하지 않는다.
        """
        parent_dir = QFileDialog.getExistingDirectory(
            self, tr_text("휴대용 아카이브를 저장할 폴더 선택")
        )
        if not parent_dir:
            return
        default_name = f"MDLogger-export-{datetime.now():%Y%m%d-%H%M%S}"
        name, ok = QInputDialog.getText(
            self,
            tr_text("휴대용 아카이브 내보내기"),
            tr_text("아카이브 폴더 이름"),
            text=default_name,
        )
        if not ok or not name.strip():
            return
        target = Path(parent_dir) / name.strip()
        try:
            self._games.export_portable_archive(
                target,
                profile_kind=self._profile.kind if self._profile else ProfileKind.GUEST,
            )
        except Exception as error:  # noqa: BLE001 - 내보내기 실패를 사용자에게 안내
            kind = error.kind if isinstance(error, PortableArchiveError) else None
            if kind is PortableArchiveErrorKind.ALREADY_EXISTS:
                message = (
                    "같은 이름의 폴더가 이미 있습니다. 다른 이름으로 저장해 주세요."
                )
            elif kind is PortableArchiveErrorKind.TOO_LARGE:
                message = (
                    "기록 수 또는 데이터 크기가 아카이브 내보내기 한도를 넘었습니다."
                )
            elif kind is PortableArchiveErrorKind.INVALID_CONTENT:
                message = (
                    "일부 기록의 형식이 올바르지 않아 아카이브를 만들지 못했습니다."
                )
            else:
                message = "아카이브를 저장하지 못했습니다. 저장 공간과 대상 폴더의 쓰기 권한을 확인해 주세요."
            QMessageBox.critical(
                self,
                tr_text("휴대용 아카이브 내보내기 실패"),
                tr_text(message),
                QMessageBox.StandardButton.Ok,
            )
            return
        QMessageBox.information(
            self,
            tr_text("내보내기"),
            tr_text("휴대용 아카이브 저장 완료:\n{target}", target=target),
            QMessageBox.StandardButton.Ok,
        )

    def _import_portable(self) -> None:
        """휴대용 아카이브를 선택해 현재 프로필 DB로 가져온다.

        대상 DB 경로는 현재 프로필의 DB를, 없으면 기본 DB 경로를 쓴다. 실제
        가져오기와 결과/오류 안내는 `PortableImportDialog`가 담당하고, 성공 시
        통계/기록을 갱신하고 가져온 기록이 동기화되도록 즉시 동기화를 요청한다.
        """
        target = self._profile.database_path if self._profile else DB_PATH
        dialog = PortableImportDialog(target, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.data_changed.emit()
        self.records_imported.emit()
        self.refresh()
