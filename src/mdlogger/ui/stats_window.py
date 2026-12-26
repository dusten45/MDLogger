"""Statistics and record management for the current local profile."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import (
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import QShowEvent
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
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..enums import (
    rank_tiers_for_language,
)
from ..game_service import GameService, SaveResult
from ..i18n import (
    deck_display_name,
    mode_display_name,
    rank_tier_label,
    result_label,
    tr_text,
    turn_order_label,
)
from ..models import RANK_DIVISION_MAX, RANK_TIER_INDEX
from ..paths import DB_PATH
from ..profiles import ProfileContext, ProfileKind
from .analysis_panels import DeckPanel, OverviewPanel, SeasonPanel
from .chart_loader import ChartLoader
from .deletion import confirm_deletion
from .record_model import RecordModel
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


if TYPE_CHECKING:
    import pyqtgraph as pg


class StatsWindow(QWidget):
    data_changed = Signal()  # 편집/삭제로 데이터가 바뀜(메인 헤더 갱신용)

    def __init__(
        self,
        games: GameService,
        decks: list[str],
        theme: ThemeController | None = None,
        profile: ProfileContext | None = None,
        charts: ChartLoader | None = None,
    ):
        super().__init__()
        self._games = games
        self._decks = decks
        self._theme = theme
        self._profile = profile
        self._colors = LIGHT_COLORS
        self._charts = charts or ChartLoader()
        self._charts.finished.connect(self._charts_loaded)
        self._chart_pending = False
        self._draw_queued = False
        self._score_pending = False
        self._plot: pg.PlotWidget | None = None
        self._chart_panel: QWidget | None = None
        self._memo_enabled = True
        self._revision: tuple[int, int] | None = None
        self._rendered: dict[str, str | None] = {}
        self._deck_panel: DeckPanel | None = None
        self._seasons: SeasonPanel | None = None
        self._season_options: list[sqlite3.Row] | None = None
        self._records: RecordModel | None = None
        self._selected_record: int | None = None

        app = QApplication.instance()
        self._app: QApplication | None = app if isinstance(app, QApplication) else None

        self.setWindowTitle(tr_text("통계 / 기록"))
        self.resize(scaled(760), scaled(600))
        self.setMinimumWidth(scaled(360))

        self._modes: list[sqlite3.Row] = []
        self._mode_id: str | None = None  # None = 전체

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
        self._retry.clicked.connect(self._retry_load)
        self._retry.hide()
        outer.addWidget(self._retry)

        self._tabs = QTabWidget()
        self._stats_tab = self._build_stats_tab()
        self._records_tab = QWidget()
        self._tabs.addTab(self._stats_tab, tr_text("통계"))
        self._tabs.addTab(self._records_tab, tr_text("기록 관리"))
        outer.addWidget(self._tabs)
        self._tabs.currentChanged.connect(self.refresh)
        self._subtabs.currentChanged.connect(self.refresh)

        if self._theme is not None:
            self._theme.theme_changed.connect(self._apply_theme)
            self._theme.accent_changed.connect(self._apply_theme)
        elif self._app is not None:
            self._app.styleHints().colorSchemeChanged.connect(self._apply_theme)

        self._apply_theme()
        self.refresh()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._chart_pending and self._overview.isVisible():
            self._schedule_charts()

    def prepare_overview(self) -> None:
        """Finish the hidden overview during a separate idle interval."""
        self.ensurePolished()
        if layout := self.layout():
            layout.activate()
        if self._chart_pending and self._charts.ready:
            self._overview.draw_chart()
            self._chart_pending = False

    # ===== 통계 탭 =====
    def _build_stats_tab(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(METRICS.space_3)

        self._subtabs = QTabWidget()
        for title in ("종합 분석", "덱 분석", "시즌 비교"):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            self._subtabs.addTab(scroll, tr_text(title))
        scroll = self._panel_scroll(0)
        self._overview = OverviewPanel(scroll.viewport())
        self._overview.chart_requested.connect(self._schedule_charts)
        scroll.setWidget(self._overview)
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

    def _panel_scroll(self, index: int) -> QScrollArea:
        scroll = self._subtabs.widget(index)
        assert isinstance(scroll, QScrollArea)
        return scroll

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

        self._plot_stack = QStackedWidget()
        self._plot_stack.setMinimumHeight(scaled(200))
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
    def _build_records_tab(self) -> None:
        v = QVBoxLayout(self._records_tab)
        v.setSpacing(METRICS.space_2)
        self._records_stack = QStackedWidget(self._records_tab)
        self._rtable = QTableView(self._records_stack)
        self._rtable.setAccessibleName(tr_text("기록 관리"))
        self._records = RecordModel(self._games, self._rtable)
        self._records.read_failed.connect(
            self._record_error, Qt.ConnectionType.QueuedConnection
        )
        self._rtable.setModel(self._records)
        self._rtable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._rtable.verticalHeader().hide()
        self._rtable.setShowGrid(False)
        self._rtable.setAlternatingRowColors(True)
        self._rtable.verticalHeader().setDefaultSectionSize(
            METRICS.control_height_small
        )
        self._rtable.setWordWrap(False)
        self._rtable.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._rtable.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._rtable.setHorizontalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        # 기록 테이블은 선택된 행의 current-cell 경계를 뚜렷하게 보여준다(§9.4).
        self._rtable.setProperty("statsTable", True)
        self._rtable.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._rtable.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        rhead = self._rtable.horizontalHeader()
        # Bound work by the number of columns, not the number of matches.
        # Leave room for localized labels and let the user resize long text.
        rhead.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        rhead.setMaximumSectionSize(scaled(280))
        metrics = self._rtable.fontMetrics()
        padding = METRICS.space_4 + METRICS.space_2
        mode_width = max(
            (
                metrics.horizontalAdvance(mode_display_name(row["display_name"]))
                for row in self._modes
            ),
            default=0,
        )
        widths = (
            scaled(56),
            metrics.horizontalAdvance("2026-12-31T23:59:59") + padding,
            scaled(54),
            min(scaled(175), mode_width + padding),
            metrics.horizontalAdvance(turn_order_label("second")) + padding,
            scaled(136),
            scaled(136),
            scaled(45),
            scaled(100),
            scaled(165),
            scaled(210),
        )
        for column, width in enumerate(widths):
            self._rtable.setColumnWidth(
                column, max(width, rhead.sectionSizeHint(column) + METRICS.space_1)
            )
        rhead.setStretchLastSection(True)
        self._rtable.setColumnHidden(10, not self._memo_enabled)
        self._rtable.doubleClicked.connect(self._edit_selected)
        self._rtable.selectionModel().selectionChanged.connect(
            self._update_record_actions
        )

        self._records_empty = QLabel(
            tr_text(
                "기록이 없습니다.\n메인 화면에서 첫 듀얼 결과를 저장하면 여기에 표시됩니다."
            )
        )
        self._records_empty.setWordWrap(True)
        self._records_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_style_property(self._records_empty, "tone", "muted")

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
        self._refresh_btn.clicked.connect(self._retry_load)
        self._edit_btn.setEnabled(False)
        self._del_btn.setEnabled(False)
        self._edit_btn.setToolTip(tr_text("편집할 기록을 먼저 선택하세요"))
        self._del_btn.setToolTip(tr_text("삭제할 기록을 먼저 선택하세요"))
        b.addWidget(self._edit_btn)
        b.addWidget(self._del_btn)
        b.addStretch(1)
        b.addWidget(self._refresh_btn)
        v.addLayout(b)
        # The tab is already visible. Show its controls together so the table
        # paints once at its final height, with space reserved for the buttons.
        for widget in (
            self._edit_btn,
            self._del_btn,
            self._refresh_btn,
            self._records_stack,
        ):
            widget.show()
        # The table owns its solid background. Parent layout updates can then
        # repaint the tab frame without asking for every visible cell again.
        self._rtable.viewport().setAutoFillBackground(True)

    def _apply_theme(self) -> None:
        self._colors = current_colors(self._app)
        self._overview.apply_theme()
        if self._plot is not None:
            self._style_plot()
            if self._mode_id is not None:
                self._score_pending = True
                self._schedule_charts()

    def _style_plot(self) -> None:
        import pyqtgraph as pg

        assert self._plot is not None
        self._plot.setBackground(self._colors.surface)
        plot_item = self._plot.getPlotItem()
        for name in ("left", "bottom"):
            axis = plot_item.getAxis(name)
            axis.setPen(pg.mkPen(self._colors.chart_grid))
            axis.setTextPen(pg.mkPen(self._colors.chart_axis))
        self._plot.showGrid(x=True, y=True, alpha=0.5)

    def _retry_load(self) -> None:
        self._revision = None
        self.refresh()

    def _refresh_modes(self) -> None:
        modes = self._games.get_play_modes()
        if self._modes == modes and self._mode_filter.count():
            return
        self._modes = modes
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

    def refresh(self) -> None:
        records = self._tabs.currentIndex() == 1
        view = self._subtabs.currentIndex()
        page = "records" if records else ("overview", "decks", "seasons")[view]
        self._mode_bar.setVisible(page != "seasons")
        mode = None if page == "seasons" else self._mode_id
        try:
            revision = self._games.revision()
            if revision != self._revision:
                self._refresh_modes()
                self._rendered.clear()
                self._season_options = None
                self._revision = revision
            if mode and self._mode_filter.currentIndex() < 0:
                raise ValueError("Missing mode")
            if page not in self._rendered or self._rendered[page] != mode:
                if records:
                    self._refresh_records()
                elif view == 0:
                    data = self._games.get_analysis("overview", mode)
                    self._chart_pending = False
                    self._score_pending = (
                        mode is not None and len(data["series"]) >= _PLOT_MIN_POINTS
                    )
                    if self._chart_panel is not None:
                        self._chart_panel.hide()
                    self._overview.display(data)
                    if mode is not None and not self._score_pending:
                        self._refresh_plot()
                    elif self._score_pending and not self._charts.ready:
                        selected = self._selected_mode()
                        if selected is not None:
                            self._show_score_panel(selected["standing_kind"])
                            self._sparse_label.setText(
                                tr_text("그래프를 준비하고 있습니다…")
                            )
                            self._plot_stack.setCurrentWidget(self._sparse_label)
                elif view == 1:
                    if self._deck_panel is None:
                        scroll = self._panel_scroll(1)
                        self._deck_panel = DeckPanel(self._decks, scroll.viewport())
                        scroll.setWidget(self._deck_panel)
                    self._deck_panel.display(self._games.get_analysis("decks", mode))
                else:
                    self._refresh_seasons()
                self._rendered[page] = mode
        except (sqlite3.Error, OSError, ValueError):
            self._rendered.pop(page, None)
            self._retry.show()
            self._tabs.currentWidget().setVisible(not records)
            if not records:
                self._subtabs.currentWidget().hide()
            return
        self._retry.hide()
        self._tabs.currentWidget().show()
        if not records:
            self._subtabs.currentWidget().show()
        if page == "overview" and (self._score_pending or self._chart_pending):
            self._schedule_charts()

    def _refresh_seasons(self) -> None:
        if self._seasons is None:
            scroll = self._panel_scroll(2)
            self._seasons = SeasonPanel(scroll.viewport())
            self._seasons.changed.connect(self._season_changed)
            scroll.setWidget(self._seasons)
        if self._season_options is None:
            self._season_options = self._games.get_analysis("seasons")["available"]
        pair = self._seasons.select(self._season_options)
        if pair:
            self._seasons.display(
                self._games.get_analysis("seasons", pair[0], pair[1]),
                frozenset(self._decks),
            )

    def _season_changed(self) -> None:
        self._rendered.pop("seasons", None)
        self.refresh()

    def set_decks(self, decks: list[str]) -> None:
        if self._decks != decks:
            self._decks = decks
            if self._deck_panel is not None:
                self._deck_panel.set_themes(decks)
            for page in ("decks", "seasons", "records"):
                self._rendered.pop(page, None)

    def set_memo_enabled(self, enabled: bool) -> None:
        self._memo_enabled = enabled
        if self._records is not None:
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

    def _schedule_charts(self) -> None:
        self._chart_pending = True
        if not self._charts.ready:
            self._overview.set_chart_error(False)
            if self.isVisible():
                self._charts.prepare()
        elif not self._draw_queued:
            self._draw_queued = True
            QTimer.singleShot(0, self, self._draw_charts)

    @Slot()
    def _charts_loaded(self) -> None:
        if not self._chart_pending:
            return
        if self._charts.ready:
            self._schedule_charts()
        else:
            self._overview.set_chart_error(True)
            if self._score_pending and self._chart_panel is not None:
                self._sparse_label.setText(tr_text("그래프를 불러오지 못했습니다."))
            self._retry.show()

    def _draw_charts(self) -> None:
        self._draw_queued = False
        if not self.isVisible() or not self._overview.isVisible():
            return
        self._chart_pending = False
        self._overview.draw_chart()
        if self._score_pending:
            self._score_pending = False
            self._refresh_plot()

    def _refresh_plot(self) -> None:
        mode = self._selected_mode()
        if mode is None or not self._overview.data:
            return
        self._show_score_panel(mode["standing_kind"])
        kind = mode["standing_kind"]
        rows = [
            row for row in self._overview.data["series"] if row["standing_kind"] == kind
        ]
        if kind == "rank":
            self._render_series(rows, "rank")
        elif kind == "rating":
            self._render_series(
                [r for r in rows if r["rating_after"] is not None], "rating"
            )
        else:
            self._render_series(
                [r for r in rows if r["event_points_after"] is not None], "score"
            )

    def _show_score_panel(self, kind: str) -> None:
        if self._chart_panel is None:
            self._chart_panel = self._build_chart_panel()
            self._overview.chart.addWidget(self._chart_panel)
        title = {"rank": "랭크 진행", "rating": "레이팅 추이"}.get(kind, "누적 점수")
        self._chart_title.setText(tr_text(title))
        self._chart_panel.show()

    def _ensure_plot(self) -> pg.PlotWidget:
        import pyqtgraph as pg

        if self._plot is None:

            class ScaledPlotWidget(pg.PlotWidget):
                def sizeHint(self) -> QSize:
                    return QSize(scaled(600), scaled(480))

                def minimumSizeHint(self) -> QSize:
                    return self.sizeHint()

            self._plot = ScaledPlotWidget(
                axisItems={"bottom": pg.DateAxisItem(utcOffset=0)}
            )
            self._line = self._plot.plot()
            self._scatter = pg.ScatterPlotItem(hoverable=True, size=scaled(11))
            self._plot.addItem(self._scatter)
            self._plot_stack.addWidget(self._plot)
            self._style_plot()
        return self._plot

    def _set_rank_axis_ticks(self) -> None:
        """랭크 그래프 Y축 tick을 사람이 읽는 티어 이름으로 설정한다(spec §5.5)."""
        assert self._plot is not None
        axis = self._plot.getAxis("left")
        ticks = [
            (index * RANK_DIVISION_MAX, label)
            for index, (_, label) in enumerate(rank_tiers_for_language())
        ]
        axis.setTicks([ticks])

    def _render_series(self, rows, kind: str) -> None:
        """모드별 시계열을 그린다. 승/패는 색상 외 marker 모양으로 구분한다(§9.3)."""
        xs: list[float] = []
        ys: list[float] = []
        symbols = []
        points: list[sqlite3.Row] = []
        for row in rows:
            try:
                # Anchor wall-clock values to UTC only for plotting, as on the web.
                played = datetime.fromisoformat(row["played_at"])
                ts = played.replace(tzinfo=UTC).timestamp()
            except (TypeError, ValueError):
                continue
            if kind == "rank":
                tier = row["rank_tier_after"]
                division = row["rank_division_after"]
                if tier is None or division is None:
                    continue
                y = (RANK_TIER_INDEX[tier] + 1) * RANK_DIVISION_MAX - int(division)
            elif kind == "rating":
                y = row["rating_after"] or 0
            else:
                y = row["event_points_after"] or 0
            xs.append(ts)
            ys.append(float(y))
            is_win = row["result"] == "win"
            symbols.append("o" if is_win else "x")
            points.append(row)

        def value_text(row: sqlite3.Row) -> str:
            if kind == "rank":
                return f"{rank_tier_label(row['rank_tier_after'])} {row['rank_division_after']}"
            if kind == "rating":
                return tr_text("레이팅 {rating}", rating=f"{row['rating_after']:,}")
            return tr_text("점수 {score}", score=f"{row['event_points_after']:,}")

        if not xs:
            self._plot_stack.setCurrentWidget(self._empty_label)
            return

        if len(xs) < _PLOT_MIN_POINTS:
            self._sparse_label.setText(
                tr_text(
                    "기록이 {count}개뿐이라 추세를 표시하지 않습니다.\n최근 {latest}",
                    count=len(xs),
                    latest=value_text(points[-1]),
                )
            )
            self._plot_stack.setCurrentWidget(self._sparse_label)
            return

        def _tip(x: float, y: float, data: int | None) -> str:
            # hover 시 정확한 값/시각을 tooltip으로 제공한다 (§9.3)
            if data is None:
                return ""
            when, value = points[data]["played_at"], value_text(points[data])
            return f"{when}\n{value}" if when else value

        import pyqtgraph as pg

        colors = self._colors
        win_brush = pg.mkBrush(colors.success)
        loss_brush = pg.mkBrush(colors.danger)
        plot = self._ensure_plot()
        plot.getPlotItem().getAxis("left").setTicks(None)
        self._plot_stack.setCurrentWidget(plot)
        label = {
            "rank": tr_text("랭크"),
            "rating": tr_text("레이팅"),
            "score": tr_text("누적 점수"),
        }[kind]
        plot.setLabel("left", label, color=colors.chart_axis)
        if kind == "rank":
            self._set_rank_axis_ticks()
        self._line.setData(
            xs,
            ys,
            stepMode="right" if kind == "rank" else None,
            pen=pg.mkPen(colors.chart_primary, width=scaled(2)),
        )
        self._scatter.setData(
            x=xs,
            y=ys,
            brush=[win_brush if symbol == "o" else loss_brush for symbol in symbols],
            symbol=symbols,
            pen=pg.mkPen(colors.surface),
            tip=_tip,
            data=range(len(points)),
        )

    def _refresh_records(self) -> None:
        if self._records is None:
            self._build_records_tab()
        assert self._records is not None
        self._records.reload(self._mode_id, self._modes, frozenset(self._decks))
        self._records_stack.setCurrentIndex(0 if self._records.rowCount() else 1)
        self._update_record_actions()

    @Slot()
    def _record_error(self) -> None:
        self._rendered.pop("records", None)
        if self._tabs.currentIndex() == 1:
            self._records_tab.hide()
            self._retry.show()

    # ===== 편집 / 삭제 =====
    def _selected_id(self) -> int | None:
        return self._selected_record

    def _update_record_actions(self) -> None:
        # Keep the selected identity even when scrolling evicts its page and
        # a concurrent sync changes the row order before the next refresh.
        selected = self._rtable.selectionModel().selectedRows()
        self._selected_record = (
            selected[0].data(Qt.ItemDataRole.UserRole) if selected else None
        )
        has_selection = self._selected_record is not None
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
        from .edit_dialog import EditDialog

        # Ctrl+arrow can move keyboard focus independently of the selected row.
        index = self._rtable.selectionModel().selectedRows()[0].row()
        revision = self._revision
        dlg = EditDialog(self._games, self._decks, row, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            updated = self._games.get_game(gid)
            current = self._games.revision()
            if (
                self._records is not None
                and updated is not None
                and revision is not None
                and revision == self._revision
                and revision[1] == current[1]
                and self._selected_id() == gid
                and self._rtable.selectionModel().isRowSelected(index)
                and all(
                    row[key] == updated[key]
                    for key in ("played_at", "sync_id", "play_context_id")
                )
            ):
                self._records.update_record(index, updated)
                self._revision = current
                self._season_options = None
                self._rendered = {"records": self._mode_id}
            else:
                self.refresh()
        except (sqlite3.Error, OSError):
            self._revision = None
            self._rendered.clear()
            QMessageBox.warning(
                self,
                tr_text("저장"),
                tr_text(
                    "변경 사항은 저장했습니다. 동기화 상태와 기록 목록을 다시 확인해 주세요."
                ),
            )
        self.data_changed.emit()

    def _delete_selected(self) -> None:
        gid = self._selected_id()
        if gid is None:
            QMessageBox.information(
                self, tr_text("삭제"), tr_text("삭제할 행을 먼저 선택하세요.")
            )
            return

        def question(row: dict) -> str:
            summary = (
                f"{result_label(row['result'], default=str(row['result'] or ''))} · "
                f"{deck_display_name(row['opp_deck'], themes=self._decks)} · {row['played_at']}"
            )
            return tr_text("다음 기록을 삭제할까요?\n\n{summary}", summary=summary)

        result = confirm_deletion(
            self, self._games, tr_text("기록 삭제"), question, game_id=gid
        )
        if result in (SaveResult.CONFLICT, SaveResult.SAVED):
            self.refresh()
        if result is SaveResult.SAVED:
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
        from ..portable import PortableArchiveError, PortableArchiveErrorKind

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
        from .portable_import_dialog import PortableImportDialog

        target = self._profile.database_path if self._profile else DB_PATH
        dialog = PortableImportDialog(target, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.data_changed.emit()
        self.refresh()
