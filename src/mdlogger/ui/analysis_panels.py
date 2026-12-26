"""Presentation of the three personal analysis views."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import analytics as a
from ..deck_selection import parse_deck
from ..i18n import deck_display_name, mode_display_name, result_label
from ..i18n import tr_text as tr
from .theme import METRICS, current_colors, scaled, set_style_property
from .widgets import SearchableDeckCombo

if TYPE_CHECKING:
    import pyqtgraph as pg

_FIELDS: tuple[tuple[a.Field, str], ...] = (
    ("overall", "전체 승률"),
    ("first", "선공 승률"),
    ("second", "후공 승률"),
    ("turns", "평균 턴"),
)


def _label(text: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setWordWrap(True)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def _configure_table(table: QTableView, title: str) -> None:
    table.setAccessibleName(tr(title))
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.verticalHeader().hide()
    table.horizontalHeader().setStretchLastSection(True)
    table.setMinimumHeight(scaled(200))
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)


def _table(title: str, parent: QWidget) -> QTableWidget:
    table = QTableWidget(parent)
    _configure_table(table, title)
    return table


def _fill(table: QTableWidget, headers: list[str], rows: list, *, expand=False):
    table.setUpdatesEnabled(False)
    try:
        table.clearContents()
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels([tr(text) for text in headers])
        table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                cell = QTableWidgetItem(str(value))
                cell.setToolTip(str(value))
                table.setItem(i, j, cell)
        table.resizeColumnsToContents()
        for column in range(table.columnCount()):
            table.setColumnWidth(
                column, min(table.columnWidth(column) + METRICS.space_2, scaled(270))
            )
        table.resizeRowsToContents()
        if expand:
            table.setFixedHeight(
                table.horizontalHeader().height()
                + table.verticalHeader().length()
                + table.horizontalScrollBar().sizeHint().height()
                + scaled(8)
            )
    finally:
        table.setUpdatesEnabled(True)


def _rate(wins: int, games: int) -> str:
    if not games:
        return "—"
    sample = tr("{wins}승/{games}판", wins=wins, games=games)
    return f"{a.decimal(100 * wins, games)}% · {sample}\n{tr('90% 신뢰 구간')} {a.interval(wins, games)}"


def _metric(summary: a.Summary, field: a.Field):
    value, n = summary.sample(field)
    if field == "turns":
        return f"{a.decimal(value, n)} · {tr('{n}판', n=n)}"
    return _rate(value, n)


def _comparison(left: a.Summary, right: a.Summary, *, recent=False) -> list:
    rows = []
    for field, label in _FIELDS:
        change = (
            a.difference(right, left, field)
            if recent
            else a.difference(left, right, field)
        )
        if recent and left.games == right.games:
            change = "—"
        if change != "—":
            change += " " + tr("턴") if field == "turns" else "%p"
        rows.append((tr(label), _metric(left, field), _metric(right, field), change))
    return rows


class OverviewPanel(QWidget):
    chart_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.data: a.Overview | None = None
        self.points: list[int] = []
        layout = QVBoxLayout(self)
        self.record = _label()
        set_style_property(self.record, "role", "section")
        layout.addWidget(self.record)
        self.streak = _label()
        self.results = _label()
        layout.addWidget(self.streak)
        layout.addWidget(self.results)
        controls = QHBoxLayout()
        self.window_size = QComboBox(self)
        self.window_size.setAccessibleName(tr("최근 경기"))
        for n in a.WINDOWS:
            self.window_size.addItem(tr("{n}판", n=n), n)
        self.window_size.setCurrentIndex(self.window_size.findData(a.DEFAULT_WINDOW))
        self.window_size.currentIndexChanged.connect(self._update_recent)
        controls.addWidget(self.window_size)
        self.sample = _label()
        controls.addWidget(self.sample, 1)
        layout.addLayout(controls)
        self.summary = _table("종합 분석", self)
        layout.addWidget(self.summary)
        self.plot: pg.PlotWidget | None = None
        self._plot_stack = QStackedWidget()
        self._plot_stack.setMinimumHeight(scaled(200))
        self._loading = _label(tr("그래프를 준비하고 있습니다…"))
        self._loading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._plot_stack.addWidget(self._loading)
        layout.addWidget(self._plot_stack)
        point = QHBoxLayout()
        self.index = QSpinBox()
        self.index.setPrefix("#")
        self.index.setAccessibleName(tr("경기 순번"))
        self.index.valueChanged.connect(self._show_point)
        self.detail = _label()
        point.addWidget(self.index)
        point.addWidget(self.detail, 1)
        layout.addLayout(point)
        self.chart = QVBoxLayout()
        layout.addLayout(self.chart)

    def set_chart_error(self, failed: bool):
        self._loading.setText(
            tr("그래프를 불러오지 못했습니다.")
            if failed
            else tr("그래프를 준비하고 있습니다…")
        )

    def apply_theme(self):
        if self.plot is None:
            return
        import pyqtgraph as pg

        app = QApplication.instance()
        colors = current_colors(app if isinstance(app, QApplication) else None)
        self.plot.setBackground(colors.surface)
        for name in ("left", "bottom"):
            axis = self.plot.getPlotItem().getAxis(name)
            axis.setPen(pg.mkPen(colors.chart_grid))
            axis.setTextPen(pg.mkPen(colors.chart_axis))
        self.plot.setLabel("left", tr("이동 승률") + " (%)", color=colors.chart_axis)
        self.plot.setLabel("bottom", tr("경기 순번"), color=colors.chart_axis)
        self.plot.showGrid(x=True, y=True, alpha=0.4)
        self._curve.setPen(pg.mkPen(colors.chart_primary, width=scaled(2)))
        self._marker.setBrush(pg.mkBrush(colors.chart_primary))

    def display(self, data: a.Overview):
        self.data = data
        summary = data["summary"]
        outcomes = data["outcomes"]
        self.record.setText(
            tr(
                "{total}판 {wins}승 {losses}패",
                total=summary.games,
                wins=summary.wins,
                losses=summary.games - summary.wins,
            )
            if outcomes
            else tr("기록이 없습니다.")
        )
        last, n, w, losses = a.streaks(outcomes)
        current = "—"
        if n == 1:
            current = tr("직전 승" if last == "W" else "직전 패")
        elif n:
            current = tr("{n}연승" if last == "W" else "{n}연패", n=n)
        self.streak.setText(
            "   ·   ".join(
                [
                    tr("현재 연속 결과") + " " + current,
                    tr("최다 연승") + " " + (str(w) if n else "—"),
                    tr("최다 연패") + " " + (str(losses) if n else "—"),
                ]
            )
        )
        recent = "  ".join(
            result_label("win" if r == "W" else "lose") for r in outcomes[-10:]
        )
        self.results.setText(
            tr("최근 10판") + "   " + (recent or "—") + "   → " + tr("최신")
        )
        self._update_recent()

    def _update_recent(self):
        if not self.data:
            return
        n = self.window_size.currentData()
        outcomes = self.data["outcomes"]
        recent = a.summarize(self.data["recent_rows"][-n:])
        self.sample.setText(tr("최근 {n}판 / 선택 {size}판", n=recent.games, size=n))
        _fill(
            self.summary,
            ["지표", "최근", "전체", "차이"],
            _comparison(recent, self.data["summary"], recent=True),
            expand=True,
        )
        self.points = a.rolling_wins(outcomes, n)
        self._plot_stack.setVisible(bool(self.points))
        self.index.setVisible(bool(self.points))
        if not self.points:
            self.detail.setText(
                tr("이동 승률")
                + " · "
                + tr("{n}판 더 필요합니다.", n=n - len(outcomes))
            )
            return
        if self.plot is None:
            self._plot_stack.setCurrentWidget(self._loading)
        with QSignalBlocker(self.index):
            self.index.setRange(n, len(outcomes))
            self.index.setValue(len(outcomes))
        self._show_point()
        self.chart_requested.emit()

    def draw_chart(self):
        if not self.points or self.data is None:
            return
        if self.plot is None:
            import pyqtgraph as pg

            self.plot = pg.PlotWidget(enableMenu=False)
            self.plot.setMouseEnabled(x=False, y=False)
            # The axes are always a percentage and a game number. Reserve tick
            # space once so the first paint does not resize the whole plot.
            metrics = self.plot.fontMetrics()
            left = self.plot.getAxis("left")
            left.enableAutoSIPrefix(False)
            left.setTicks([[(n, str(n)) for n in range(0, 101, 25)]])
            left.setStyle(
                autoExpandTextSpace=False,
                tickTextWidth=metrics.horizontalAdvance("100") + METRICS.space_1,
            )
            bottom = self.plot.getAxis("bottom")
            bottom.enableAutoSIPrefix(False)
            bottom.setStyle(
                autoExpandTextSpace=False,
                tickTextHeight=metrics.height() + METRICS.space_1,
            )
            self._curve = self.plot.plot()
            self._marker = pg.ScatterPlotItem(size=scaled(10))
            self.plot.addItem(self._marker)
            self.apply_theme()
            self._plot_stack.addWidget(self.plot)
            self._plot_stack.setCurrentWidget(self.plot)
        n = self.window_size.currentData()
        games = len(self.data["outcomes"])
        self._curve.setData(
            list(range(n, games + 1)), [100 * w / n for w in self.points]
        )
        # Only label real game numbers, including a one-point series. Leave
        # room at the edges for the endpoint labels and the selected marker.
        plot = self.plot.getPlotItem()
        steps = min(4, games - n)
        ticks = [n + i * (games - n) // max(steps, 1) for i in range(steps + 1)]
        plot.getAxis("bottom").setTicks([[(i, str(i)) for i in ticks]])
        plot.setYRange(0, 100, padding=0.05)
        plot.setXRange(n - 0.5, games + 0.5, padding=0.05)
        self._show_point()

    def _show_point(self):
        n = self.window_size.currentData()
        index = self.index.value()
        wins = self.points[index - n]
        self.detail.setText(_rate(wins, n))
        if self.plot is not None:
            self._marker.setData([index], [100 * wins / n])


class _DeckModel(QAbstractTableModel):
    """Format names and confidence intervals only for the requested cells."""

    def __init__(self, parent: QTableView):
        super().__init__(parent)
        self._headers = [
            tr(text)
            for text in ("덱", "경기", "승", "패", "승률", "선공 승률", "후공 승률")
        ]
        self._groups: list[tuple[str, a.Summary]] = []
        self.themes: frozenset[str] = frozenset()

    def replace(self, groups: list[tuple[str, a.Summary]]) -> None:
        self.beginResetModel()
        self._groups = groups
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._groups)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if (
            role == Qt.ItemDataRole.DisplayRole
            and orientation == Qt.Orientation.Horizontal
            and 0 <= section < len(self._headers)
        ):
            return self._headers[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        if not index.isValid():
            return None
        name, summary = self._groups[index.row()]
        column = index.column()
        if column == 0:
            return deck_display_name(name, themes=self.themes)
        if column == 1:
            return str(summary.games)
        if column == 2:
            return str(summary.wins)
        if column == 3:
            return str(summary.games - summary.wins)
        return _metric(summary, ("overall", "first", "second")[column - 4])


class _DeckTable(QTableView):
    def __init__(self, title: str, parent: QWidget):
        super().__init__(parent)
        _configure_table(self, title)
        self._model = _DeckModel(self)
        self.setModel(self._model)
        self.setWordWrap(False)
        metrics = self.fontMetrics()
        self.verticalHeader().setDefaultSectionSize(
            2 * metrics.lineSpacing() + METRICS.space_2
        )
        rate_width = (
            max(
                metrics.horizontalAdvance(line)
                for line in _rate(1000, 1000).splitlines()
            )
            + METRICS.space_4
        )
        widths = (scaled(148),) + (scaled(50),) * 3 + (rate_width,) * 3
        for column, width in enumerate(widths):
            self.setColumnWidth(
                column, max(width, self.horizontalHeader().sectionSizeHint(column))
            )

    def display(
        self,
        groups: list[tuple[str, a.Summary]],
        order: str | None,
        themes: frozenset[str],
    ) -> None:
        self._model.themes = themes
        self._model.replace(groups)
        for column in (5, 6):
            self.setColumnHidden(column, bool(order))
        self.setVisible(bool(groups))


class DeckPanel(QWidget):
    def __init__(self, themes: list[str], parent: QWidget | None = None):
        super().__init__(parent)
        self.themes = frozenset(themes)
        self.matchups: a.Matchups | None = None
        self.groups: list[tuple[str, a.Summary]] = []
        self._opponents: list[tuple[str, a.Summary]] = []
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.inputs = []
        for side in ("내 덱", "상대 덱"):
            field = SearchableDeckCombo(self)
            field.set_decks(themes)
            field.setAccessibleName(tr(side))
            field.changed.connect(self._filter)
            match = QComboBox(self)
            match.setAccessibleName(tr(side) + " · " + tr("일치 방식"))
            match.addItem(tr("테마 포함") + " · " + tr("모두 포함(AND)"), "all")
            match.addItem(tr("테마 포함") + " · " + tr("하나 이상 포함(OR)"), "any")
            match.addItem(tr("정확히 일치"), "exact")
            match.currentIndexChanged.connect(self._filter)
            form.addRow(tr(side), field)
            form.addRow(tr("일치 방식"), match)
            self.inputs.append((field, match))
        layout.addLayout(form)
        actions = QHBoxLayout()
        self.order = QComboBox(self)
        self.order.setAccessibleName(tr("선후공"))
        for key, label in ((None, "전체"), ("first", "선공"), ("second", "후공")):
            self.order.addItem(tr(label), key)
        self.order.currentIndexChanged.connect(self._filter)
        actions.addWidget(self.order)
        reset = QPushButton(tr("필터 초기화"))
        reset.clicked.connect(self.reset)
        actions.addWidget(reset)
        self.total = _label()
        actions.addWidget(self.total, 1)
        layout.addLayout(actions)
        self.tables = []
        for title in ("내 덱별 성적", "상대 덱별 매치업"):
            if self.tables:
                self.matchup_title = _label(tr(title))
                self.clear_focus = QPushButton(tr("선택 해제"))
                self.clear_focus.clicked.connect(lambda: self._focus(""))
                self.clear_focus.hide()
                heading = QHBoxLayout()
                heading.addWidget(self.matchup_title, 1)
                heading.addWidget(self.clear_focus)
                layout.addLayout(heading)
            else:
                layout.addWidget(_label(tr(title)))
            table = _DeckTable(title, self)
            self.tables.append(table)
            layout.addWidget(table)
        self.tables[0].clicked.connect(self._choose)
        self.focused_deck = ""
        for key in ("Return", "Enter", "Space"):
            shortcut = QShortcut(key, self.tables[0])
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(self._choose_current)

    def set_themes(self, themes: list[str]):
        self.themes = frozenset(themes)
        for field, _ in self.inputs:
            selected = field.current_deck()
            field.set_decks(themes)
            field.set_deck(selected)

    def display(self, data: a.DeckAnalysis):
        focused = self.focused_deck
        self.matchups = a.Matchups(data["pairs"], self.themes)
        self._filter()
        if focused:
            for row, (deck, _) in enumerate(self.groups):
                if deck == focused:
                    self.tables[0].selectRow(row)
                    self._focus(focused)
                    break

    def reset(self):
        for field, mode in self.inputs:
            field.set_deck("")
            with QSignalBlocker(mode):
                mode.setCurrentIndex(0)
        with QSignalBlocker(self.order):
            self.order.setCurrentIndex(0)
        self._filter()

    def _choose_current(self):
        self._choose(self.tables[0].currentIndex())

    def _choose(self, index: QModelIndex):
        if not index.isValid():
            return
        deck = self.groups[index.row()][0]
        self._focus("" if deck == self.focused_deck else deck)

    def _filter(self, *_args):
        if self.matchups is None:
            return
        self._mine, self._other = [
            a.DeckFilter(
                parse_deck(field.current_deck(), self.themes), mode.currentData()
            )
            for field, mode in self.inputs
        ]
        order = self.order.currentData()
        self.groups, self._opponents = self.matchups.filter(
            self._mine, self._other, order
        )
        count = sum(summary.games for _, summary in self.groups)
        self.total.setText(
            tr("{n}판", n=count) if count else tr("이 조건에 해당하는 기록이 없습니다.")
        )
        self.tables[0].display(self.groups, order, self.themes)
        self._focus("")

    def _focus(self, deck: str):
        if self.matchups is None:
            return
        self.focused_deck = deck
        order = self.order.currentData()
        title = tr("상대 덱별 매치업")
        if deck:
            opponents = self.matchups.opponents(deck, self._mine, self._other, order)
            title += " · " + deck_display_name(deck, themes=self.themes)
            title += " · " + tr("{n}판", n=sum(s.games for _, s in opponents))
        else:
            self.tables[0].clearSelection()
            opponents = self._opponents
        self.matchup_title.setText(title)
        self.clear_focus.setVisible(bool(deck))
        self.tables[1].display(opponents, order, self.themes)


class SeasonPanel(QWidget):
    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.kind = QComboBox(self)
        for key, label in (
            ("rank", "랭크전"),
            ("rating", "레이팅전"),
            ("event_points", "이벤트"),
        ):
            self.kind.addItem(tr(label), key)
        self.kind.currentIndexChanged.connect(self.reset_pair)
        form.addRow(tr("모드"), self.kind)
        self.a = QComboBox(self)
        self.b = QComboBox(self)
        for label, box in (("A", self.a), ("B", self.b)):
            form.addRow(label, box)
            box.currentIndexChanged.connect(self._changed)
        layout.addLayout(form)
        self.swap = QPushButton(tr("비교 순서 바꾸기"))
        self.swap.clicked.connect(self._swap)
        layout.addWidget(self.swap)
        self.empty = _label(tr("비교할 다른 회차가 필요합니다."))
        layout.addWidget(self.empty)
        self.table = _table("시즌 비교", self)
        layout.addWidget(self.table)
        layout.addStretch()
        self._pair: tuple[str, str] | None = None

    def _changed(self):
        self._pair = self.a.currentData(), self.b.currentData()
        self.changed.emit()

    def reset_pair(self):
        self._pair = None
        self.changed.emit()

    def _swap(self):
        # Each list excludes the other side. Swap IDs before rebuilding both lists.
        self._pair = self.b.currentData(), self.a.currentData()
        self.changed.emit()

    def select(self, available: list):
        kind = self.kind.currentData()
        options = sorted(
            (m for m in available if m["standing_kind"] == kind),
            key=lambda m: (
                bool(m["games"]),
                m["last_played_at"] or "" if kind == "event_points" else "",
                m["id"],
            ),
            reverse=True,
        )
        by_id = {m["id"]: m for m in options}
        enough = len({m["play_context_id"] for m in options}) > 1
        self.empty.setVisible(not enough)
        self.table.setVisible(enough)
        self.swap.setEnabled(enough)
        left, right = self._pair or (None, None)
        if (
            left not in by_id
            or right not in by_id
            or by_id[left]["play_context_id"] == by_id[right]["play_context_id"]
        ):
            self._pair = None
            right = options[0]["id"] if options else None
            left = next(
                (
                    m["id"]
                    for m in options
                    if m["play_context_id"] != by_id[right]["play_context_id"]
                ),
                None,
            )
        for box, chosen, other in ((self.a, left, right), (self.b, right, left)):
            with QSignalBlocker(box):
                box.clear()
                for mode in options:
                    if (
                        enough
                        and mode["play_context_id"] == by_id[other]["play_context_id"]
                    ):
                        continue
                    box.addItem(
                        mode_display_name(mode["display_name"])
                        + " · "
                        + tr("{n}판", n=mode["games"]),
                        mode["id"],
                    )
                box.setCurrentIndex(box.findData(chosen))
                box.setEnabled(enough)
        return (left, right) if enough else None

    def display(self, data: a.SeasonComparison, themes: frozenset[str]):
        left, right = data["a"], data["b"]
        x, y = left["summary"], right["summary"]
        rows = []

        def compare(label, first, second, *, streak=False):
            valid = not streak or (x.games and y.games)
            delta = second - first
            rows.append(
                (
                    tr(label),
                    first if not streak or x.games else "—",
                    second if not streak or y.games else "—",
                    (f"+{delta}" if delta > 0 else str(delta)) if valid else "—",
                )
            )

        compare("경기", x.games, y.games)
        compare("승", x.wins, y.wins)
        compare("패", x.games - x.wins, y.games - y.wins)
        rows.extend(_comparison(x, y))
        streak_a, streak_b = a.streaks(left["outcomes"]), a.streaks(right["outcomes"])
        for i, label in ((2, "최다 연승"), (3, "최다 연패")):
            compare(
                label,
                streak_a[i],
                streak_b[i],
                streak=True,
            )
        for field, label in (("top_my", "최다 사용 덱"), ("top_opp", "최다 상대 덱")):

            def top(items):
                return (
                    "\n".join(
                        deck_display_name(key, themes=themes) + " · " + tr("{n}판", n=n)
                        for key, n in items
                    )
                    or "—"
                )

            rows.append((tr(label), top(left[field]), top(right[field]), ""))
        _fill(self.table, ["지표", "A", "B", "변화"], rows, expand=True)
