"""Presentation of the three personal analysis views."""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtCore import QSignalBlocker, Qt, Signal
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

_FIELDS = (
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


def _table(title: str) -> QTableWidget:
    table = QTableWidget()
    table.setAccessibleName(tr(title))
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.verticalHeader().hide()
    table.horizontalHeader().setStretchLastSection(True)
    table.setMinimumHeight(scaled(200))
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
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


def _metric(summary: a.Summary, field: str):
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
    def __init__(self, chart: QWidget):
        super().__init__()
        self.data: dict = {}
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
        self.window_size = QComboBox()
        self.window_size.setAccessibleName(tr("최근 경기"))
        for n in a.WINDOWS:
            self.window_size.addItem(tr("{n}판", n=n), n)
        self.window_size.setCurrentIndex(1)
        self.window_size.currentIndexChanged.connect(self._update_recent)
        controls.addWidget(self.window_size)
        self.sample = _label()
        controls.addWidget(self.sample, 1)
        layout.addLayout(controls)
        self.summary = _table("종합 분석")
        layout.addWidget(self.summary)
        self.plot = pg.PlotWidget()
        self.plot.setMinimumHeight(scaled(200))
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.setMenuEnabled(False)
        layout.addWidget(self.plot)
        point = QHBoxLayout()
        self.index = QSpinBox()
        self.index.setPrefix("#")
        self.index.setAccessibleName(tr("경기 순번"))
        self.index.valueChanged.connect(self._show_point)
        self.detail = _label()
        point.addWidget(self.index)
        point.addWidget(self.detail, 1)
        layout.addLayout(point)
        self.chart = chart
        layout.addWidget(chart)
        self.apply_theme()

    def apply_theme(self):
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
        self._color = colors.chart_primary
        self._update_recent()

    def display(self, data: dict, mode: str | None):
        self.data = data
        self.chart.setVisible(mode is not None)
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
        self.plot.clear()
        self.plot.setVisible(bool(self.points))
        self.index.setVisible(bool(self.points))
        if not self.points:
            self.detail.setText(
                tr("이동 승률")
                + " · "
                + tr("{n}판 더 필요합니다.", n=n - len(outcomes))
            )
            return
        self.plot.plot(
            list(range(n, len(outcomes) + 1)),
            [100 * w / n for w in self.points],
            pen=pg.mkPen(self._color, width=scaled(2)),
        )
        self.plot.getPlotItem().setYRange(0, 100, padding=0)
        self.plot.getPlotItem().setXRange(n - 0.5, len(outcomes) + 0.5, padding=0)
        self._marker = pg.ScatterPlotItem(
            size=scaled(10), brush=pg.mkBrush(self._color)
        )
        self.plot.addItem(self._marker)
        with QSignalBlocker(self.index):
            self.index.setRange(n, len(outcomes))
            self.index.setValue(len(outcomes))
        self._show_point()

    def _show_point(self):
        n = self.window_size.currentData()
        index = self.index.value()
        wins = self.points[index - n]
        self.detail.setText(_rate(wins, n))
        self._marker.setData([index], [100 * wins / n])


class DeckPanel(QWidget):
    def __init__(self, themes: list[str]):
        super().__init__()
        self.themes = themes
        self.matchups: a.Matchups | None = None
        self.groups: list = []
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.inputs = []
        for side in ("내 덱", "상대 덱"):
            field = SearchableDeckCombo()
            field.set_decks(themes)
            field.setAccessibleName(tr(side))
            field.changed.connect(self._filter)
            match = QComboBox()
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
        self.order = QComboBox()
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
            table = _table(title)
            self.tables.append(table)
            layout.addWidget(table)
        self.tables[0].cellClicked.connect(self._choose)
        self.focused_deck = ""
        for key in ("Return", "Enter", "Space"):
            shortcut = QShortcut(key, self.tables[0])
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(self._choose_current)

    def display(self, data: dict):
        self.matchups = a.Matchups(data["pairs"], self.themes)
        self._filter()

    def reset(self):
        for field, mode in self.inputs:
            field.set_deck("")
            with QSignalBlocker(mode):
                mode.setCurrentIndex(0)
        with QSignalBlocker(self.order):
            self.order.setCurrentIndex(0)
        self._filter()

    def _choose_current(self):
        row = self.tables[0].currentRow()
        if row >= 0:
            self._choose(row, 0)

    def _choose(self, row: int, _column: int):
        deck = self.groups[row][0]
        self._focus("" if deck == self.focused_deck else deck)

    def _focus(self, deck: str):
        self.focused_deck = deck
        if not deck:
            self.tables[0].clearSelection()
        self._filter(rebuild=False)

    def _filter(self, *_args, rebuild=True):
        if self.matchups is None:
            return
        mine, other = [
            a.DeckFilter(
                parse_deck(field.current_deck(), self.themes), mode.currentData()
            )
            for field, mode in self.inputs
        ]
        order = self.order.currentData()
        if rebuild:
            self.focused_deck = ""
            self.tables[0].clearSelection()
        if self.focused_deck:
            mine = a.DeckFilter(parse_deck(self.focused_deck, self.themes), "exact")
        groups, opponents = self.matchups.filter(mine, other, order)
        if rebuild:
            self.groups = groups
        title = tr("상대 덱별 매치업")
        if self.focused_deck:
            title += " · " + deck_display_name(self.focused_deck)
            title += " · " + tr("{n}판", n=sum(s.games for _, s in opponents))
        self.matchup_title.setText(title)
        self.clear_focus.setVisible(bool(self.focused_deck))
        count = sum(summary.games for _, summary in self.groups)
        self.total.setText(
            tr("{n}판", n=count) if count else tr("이 조건에 해당하는 기록이 없습니다.")
        )
        headers = ["덱", "경기", "승", "패", "승률"]
        if not order:
            headers += ["선공 승률", "후공 승률"]
        for table, groups in zip(self.tables, (self.groups, opponents), strict=True):
            if not rebuild and table is self.tables[0]:
                continue
            rows = []
            for key, s in groups:
                row = [
                    deck_display_name(key),
                    s.games,
                    s.wins,
                    s.games - s.wins,
                    _metric(s, "overall"),
                ]
                if not order:
                    row.extend([_metric(s, "first"), _metric(s, "second")])
                rows.append(row)
            _fill(table, headers, rows)
            table.setVisible(bool(rows))


class SeasonPanel(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.kind = QComboBox()
        for key, label in (
            ("rank", "랭크전"),
            ("rating", "레이팅전"),
            ("event_points", "이벤트"),
        ):
            self.kind.addItem(tr(label), key)
        self.kind.currentIndexChanged.connect(self.reset_pair)
        form.addRow(tr("모드"), self.kind)
        self.a = QComboBox()
        self.b = QComboBox()
        for label, box in (("A", self.a), ("B", self.b)):
            form.addRow(label, box)
            box.currentIndexChanged.connect(self._changed)
        layout.addLayout(form)
        self.swap = QPushButton(tr("비교 순서 바꾸기"))
        self.swap.clicked.connect(self._swap)
        layout.addWidget(self.swap)
        self.empty = _label(tr("비교할 다른 회차가 필요합니다."))
        layout.addWidget(self.empty)
        self.table = _table("시즌 비교")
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

    def display(self, data: dict):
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
        for i, label in ((2, "최다 연승"), (3, "최다 연패")):
            compare(
                label,
                a.streaks(left["outcomes"])[i],
                a.streaks(right["outcomes"])[i],
                streak=True,
            )
        for field, label in (("top_my", "최다 사용 덱"), ("top_opp", "최다 상대 덱")):

            def top(items):
                return (
                    "\n".join(
                        deck_display_name(key) + " · " + tr("{n}판", n=n)
                        for key, n in items
                    )
                    or "—"
                )

            rows.append((tr(label), top(left[field]), top(right[field]), ""))
        _fill(self.table, ["지표", "A", "B", "변화"], rows, expand=True)
