"""재사용 UI 컴포넌트.

- SingleSelect : 상호배타 버튼/칩 단일 선택 (enum 입력 — 오타 차단)
- SearchableDeckCombo : 타이핑 필터링되는 덱 검색 콤보박스
- Stepper : −/＋ 버튼만으로 조작하는 정수 스테퍼 (키 입력 불가)
- Card : 통계 요약 카드
"""

from __future__ import annotations

from functools import cached_property, lru_cache
from unicodedata import normalize

from PySide6.QtCore import QEvent, QPoint, QRect, QSignalBlocker, QSize, Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLayoutItem,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..deck_selection import normalize_catalog, parse_deck, serialize_deck
from ..i18n import deck_display_name, deck_search_terms, result_label, tr_text
from .icons import load_icon
from .theme import (
    METRICS,
    SEGMENT_CHECKED_WEIGHT,
    FontRole,
    font_for_role,
    scaled,
    set_style_property,
)


class FlowLayout(QLayout):
    """폭을 넘으면 다음 줄로 감싸는 flow 레이아웃 (칩/버튼 그룹용).

    ``QHBoxLayout``과 달리 가용 폭을 넘는 항목을 자동으로 다음 줄로 내려
    380px 최소 폭이나 글자 확대 시에도 가로 넘침이 생기지 않게 한다(spec §7.3).
    """

    def __init__(self, parent: QWidget | None = None, *, spacing: int = -1):
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int) -> QLayoutItem | None:
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        x = rect.x()
        y = rect.y()
        line_height = 0
        spacing = self.spacing()
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + spacing
            if next_x - spacing > rect.right() and line_height > 0:
                x = rect.x()
                y = y + line_height + spacing
                next_x = x + hint.width() + spacing
                line_height = 0
            if not test_only:
                if item is self._items[-1] and isinstance(item.widget(), QLineEdit):
                    hint.setWidth(max(0, rect.right() - x + 1))
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y()


class _SegmentButton(QPushButton):
    def sizeHint(self) -> QSize:
        # Qt의 기본 여백은 유지하고 선택 시 굵어지는 글자 폭만 미리 확보한다.
        hint = super().sizeHint()
        font = self.font()
        font.setWeight(SEGMENT_CHECKED_WEIGHT)
        flags = Qt.TextFlag.TextShowMnemonic
        normal = self.fontMetrics().size(flags, self.text())
        checked = QFontMetrics(font, self).size(flags, self.text())
        hint.setWidth(hint.width() + max(0, checked.width() - normal.width()))
        return hint


class SingleSelect(QWidget):
    """(value, label) 옵션 중 하나만 선택하는 버튼 그룹.

    색상은 `theme.py`의 `role="segment"` 역할 기반 QSS로 채택한다.
    `color_map`은 하위 호환을 위해 받아들이지만 더 이상 인라인 색으로 적용하지 않는다.
    """

    changed = Signal(str)

    def __init__(self, options, *, columns: int = 0, color_map=None, parent=None):
        super().__init__(parent)
        self._buttons: dict[str, QPushButton] = {}
        self._values: dict[QPushButton, str] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        if columns > 0:
            layout: QLayout = QGridLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(METRICS.space_2)
        else:
            layout = FlowLayout(self, spacing=METRICS.space_2)

        for i, (value, text) in enumerate(options):
            btn = _SegmentButton(text, self)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(METRICS.control_height)
            btn.setAccessibleName(text)
            # 키보드/스크린 리더 접근성을 위해 포커스를 허용한다(spec §6.1)
            btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            set_style_property(btn, "role", "segment")
            btn.setFont(font_for_role(btn.font(), FontRole.LABEL))
            self._group.addButton(btn)
            self._buttons[value] = btn
            self._values[btn] = value
            if isinstance(layout, QGridLayout):
                layout.addWidget(btn, i // columns, i % columns)
            else:
                layout.addWidget(btn)

        self._group.buttonClicked.connect(self._on_clicked)

    def _on_clicked(self, btn: QPushButton) -> None:
        self.changed.emit(self._values[btn])

    def value(self) -> str | None:
        checked = self._group.checkedButton()
        return self._values.get(checked) if checked is not None else None

    def setValue(self, value: str | None) -> None:
        """프로그램적 선택 (changed 시그널은 발생하지 않음)."""
        btn = self._buttons.get(value)
        if btn is not None:
            btn.setChecked(True)
        else:
            checked = self._group.checkedButton()
            if checked is not None:
                self._group.setExclusive(False)
                checked.setChecked(False)
                self._group.setExclusive(True)


class ResultSelect(QWidget):
    """승/패 선택 (초록/빨강 legacy 유지, `result-win`/`result-loss` 역할).

    `SingleSelect`는 `segment` 역할을 강제하므로 쓰지 않고, 초록(승)/빨강(패)
    색상을 유지하는 소형 전용 위젯이다(spec §3.2). 라벨("승"/"패")이 항상
    표시되어 색상만으로 구분하지 않는다.
    """

    changed = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setAccessibleName(tr_text("이번 듀얼의 결과 선택"))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(METRICS.space_2)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        self._values: dict[QPushButton, str] = {}
        self._labels: dict[str, str] = {}
        for value, text, role in (
            ("win", result_label("win"), "result-win"),
            ("lose", result_label("lose"), "result-loss"),
        ):
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(METRICS.control_height)
            btn.setAccessibleName(text)
            btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            set_style_property(btn, "role", role)
            set_style_property(btn, "compact", True)
            btn.setFont(font_for_role(btn.font(), FontRole.LABEL))
            self._group.addButton(btn)
            self._buttons[value] = btn
            self._values[btn] = value
            self._labels[value] = text
            btn.toggled.connect(self._on_toggled)
            # 두 버튼이 항상 같은 폭을 유지해 체크 표시가 레이아웃을 밀지 않게 한다.
            layout.addWidget(btn, 1)

        self._group.buttonClicked.connect(self._on_clicked)

    def _on_clicked(self, btn: QPushButton) -> None:
        self.changed.emit(self._values[btn])

    def _on_toggled(self, checked: bool) -> None:
        """선택 상태를 색상만으로 전달하지 않도록 체크 표시(✓)를 덧붙인다."""
        btn = self.sender()
        if not isinstance(btn, QPushButton):
            return
        label = self._labels[self._values[btn]]
        btn.setText(f"✓ {label}" if checked else label)

    def value(self) -> str | None:
        checked = self._group.checkedButton()
        return self._values.get(checked) if checked is not None else None

    def setValue(self, value: str | None) -> None:
        """프로그램적 선택 (changed 시그널은 발생하지 않음)."""
        btn = self._buttons.get(value)
        if btn is not None:
            btn.setChecked(True)
        else:
            checked = self._group.checkedButton()
            if checked is not None:
                self._group.setExclusive(False)
                checked.setChecked(False)
                self._group.setExclusive(True)


@lru_cache(maxsize=512)
def _search_terms(key: str) -> tuple[str, ...]:
    # Translation aliases are bundled and independent of the UI language.
    return tuple(normalize("NFKC", term).casefold() for term in deck_search_terms(key))


class SearchableDeckCombo(QWidget):
    """Tags hold canonical keys. The line edit only filters the remaining themes."""

    changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._decks: list[str] = []
        self._themes: frozenset[str] = frozenset()
        self._selected: tuple[str, ...] = ()
        self._snapshot: tuple[str, ...] | None = None
        self._composing = False
        self._flow = FlowLayout(self, spacing=METRICS.space_1)
        self._search = QLineEdit()
        self._search.setPlaceholderText(tr_text("덱 이름 또는 별칭"))
        self._search.setMinimumHeight(METRICS.control_height_small)
        self._flow.addWidget(self._search)
        self.setFocusProxy(self._search)
        self._search.textChanged.connect(self._show)
        self._search.installEventFilter(self)

    @cached_property
    def _popup(self) -> QTreeWidget:
        popup = QTreeWidget(self)
        popup.hide()
        popup.setHeaderHidden(True)
        popup.setRootIsDecorated(False)
        popup.setColumnCount(2)
        popup.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        popup.header().setStretchLastSection(False)
        popup.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        popup.header().resizeSection(1, scaled(44))
        popup.itemClicked.connect(self._clicked)
        return popup

    def set_decks(self, decks: list[str]) -> None:
        self._decks = normalize_catalog(decks)
        self._themes = frozenset(self._decks)
        self.set_deck("")

    def set_deck(self, value: str) -> None:
        self._close()
        keys = parse_deck(value, self._themes)
        if keys == self._selected:
            self.clear_invalid()
            return
        self._select(keys, notify=False)

    def current_deck(self) -> str:
        return serialize_deck(self._selected)

    def resolve(self) -> str | None:
        return self.current_deck() or None

    def _select(self, keys: tuple[str, ...], *, notify: bool = True) -> None:
        self._selected = tuple(sorted(set(keys)))
        self.clear_invalid()
        self._flow.removeWidget(self._search)
        while self._flow.count():
            item = self._flow.takeAt(0)
            if item and (button := item.widget()):
                button.hide()
                button.deleteLater()
        for key in self._selected:
            label = deck_display_name(key, themes=self._themes)
            tag = QPushButton(f"{label}  ×")
            tag.setAutoDefault(False)
            tag.setAccessibleName(tr_text("{deck} 제거", deck=label))
            set_style_property(tag, "role", "secondary")
            tag.clicked.connect(lambda checked=False, k=key: self._remove(k))
            self._flow.addWidget(tag)
        self._flow.addWidget(self._search)
        self._flow.invalidate()
        self.updateGeometry()
        if notify:
            self.changed.emit(self.current_deck())

    def _remove(self, key: str) -> None:
        self._select(tuple(item for item in self._selected if item != key))
        self._search.setFocus()
        if self._snapshot is not None:
            self._show(self._search.text())

    def _clicked(self, item: QTreeWidgetItem, column: int) -> None:
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key and key not in self._selected:
            self._select((*self._selected, key))
            self._search.setFocus()
            if column == 1:
                self._clear_query()
                self._show("")
            else:
                self._close()

    def _clear_query(self) -> None:
        with QSignalBlocker(self._search):
            self._search.clear()
        self._composing = False

    def _close(self) -> None:
        if self._snapshot is not None:
            self._popup.hide()
            self._snapshot = None
            if app := QApplication.instance():
                app.removeEventFilter(self)
            self._clear_query()

    def hideEvent(self, event) -> None:
        self._close()
        super().hideEvent(event)

    def _show(self, query: str) -> None:
        if self._snapshot is None:
            self._snapshot = self._selected
            if app := QApplication.instance():
                app.installEventFilter(self)
        self._popup.clear()
        needle = normalize("NFKC", query.strip()).casefold()
        items = []
        for key in self._decks:
            if key in self._selected or (
                needle and not any(needle in term for term in _search_terms(key))
            ):
                continue
            label = deck_display_name(key, themes=self._themes)
            item = QTreeWidgetItem([label, "＋"])
            item.setData(0, Qt.ItemDataRole.UserRole, key)
            item.setToolTip(0, label)
            item.setToolTip(1, tr_text("{deck} 추가 후 계속 선택", deck=label))
            item.setData(1, Qt.ItemDataRole.AccessibleTextRole, item.toolTip(1))
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignCenter)
            item.setSizeHint(0, QSize(0, METRICS.control_height_small))
            items.append(item)
        if not items:
            empty = QTreeWidgetItem([tr_text("일치하는 덱이 없습니다.")])
            empty.setDisabled(True)
            items.append(empty)
        self._popup.addTopLevelItems(items)
        window = self.window()
        if self._popup.parentWidget() is not window:
            self._popup.setParent(window)
        pos = self._search.mapTo(window, QPoint(0, 0))
        width = min(window.width(), max(self.width(), scaled(260)))
        below = pos.y() + self._search.height()
        height = min(
            scaled(260),
            METRICS.control_height_small * self._popup.topLevelItemCount() + scaled(6),
        )
        above = window.height() - below < height and pos.y() > window.height() - below
        height = min(height, pos.y() if above else window.height() - below)
        self._popup.setGeometry(
            max(0, min(self.mapTo(window, QPoint()).x(), window.width() - width)),
            pos.y() - height if above else below,
            width,
            max(1, height),
        )
        self._popup.show()
        self._popup.raise_()

    def eventFilter(self, obj, event) -> bool:
        kind = event.type()
        if (
            self._snapshot is not None
            and kind == QEvent.Type.MouseButtonPress
            and isinstance(obj, QWidget)
        ):
            if (
                obj is not self
                and not self.isAncestorOf(obj)
                and obj is not self._popup
                and not self._popup.isAncestorOf(obj)
            ):
                self._close()
        if obj is not self._search:
            return False
        if kind == QEvent.Type.MouseButtonPress and self._snapshot is None:
            self._show(obj.text())
        elif (
            kind == QEvent.Type.FocusOut
            and event.reason() != Qt.FocusReason.MouseFocusReason
        ):
            self._close()
        elif kind == QEvent.Type.InputMethod:
            preedit = event.preeditString()
            self._composing = bool(preedit)
            pos = obj.cursorPosition()
            if preedit or not event.commitString():
                self._show(obj.text()[:pos] + preedit + obj.text()[pos:])
        elif kind == QEvent.Type.KeyPress and not self._composing:
            key = event.key()
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                if self._snapshot is None:
                    self._show(obj.text())
                index = (
                    self._popup.indexOfTopLevelItem(current)
                    if (current := self._popup.currentItem())
                    else -1
                )
                last = self._popup.topLevelItemCount() - 1
                if key == Qt.Key.Key_Down:
                    index = min(last, index + 1)
                else:
                    index = last if index < 0 else max(0, index - 1)
                if candidate := self._popup.topLevelItem(index):
                    self._popup.setCurrentItem(candidate)
                return True
            if self._snapshot is not None:
                if key == Qt.Key.Key_Escape:
                    self._select(self._snapshot)
                    self._close()
                    return True
                if key in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
                    if item := self._popup.currentItem():
                        self._clicked(
                            item,
                            1
                            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                            else 0,
                        )
                    return True
        return False

    def mark_invalid(self) -> None:
        set_style_property(self._search, "invalid", True)

    def clear_invalid(self) -> None:
        set_style_property(self._search, "invalid", None)


class Stepper(QWidget):
    """−/＋ 또는 아이콘 버튼만으로 조작하는 정수 스테퍼 (키 입력 없음)."""

    changed = Signal(int)

    def __init__(
        self, minimum: int = 1, maximum: int = 99, value: int = 1, parent=None
    ):
        super().__init__(parent)
        self._min = minimum
        self._max = maximum
        self._value = max(minimum, min(maximum, value))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(METRICS.space_2)

        self._minus = self._step_button("−", "minus", tr_text("소요 턴 감소"))
        self._plus = self._step_button("＋", "plus", tr_text("소요 턴 증가"))

        self._label = QLabel(str(self._value))
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setMinimumWidth(scaled(48))
        self._label.setFont(font_for_role(self._label.font(), FontRole.SECTION))

        self._minus.clicked.connect(lambda: self.set_value(self._value - 1))
        self._plus.clicked.connect(lambda: self.set_value(self._value + 1))

        layout.addWidget(self._minus)
        layout.addWidget(self._label)
        layout.addWidget(self._plus)
        layout.addStretch(1)

    def _step_button(
        self, text: str, icon_name: str, accessible_name: str
    ) -> QPushButton:
        btn = QPushButton(text)
        # 진행 정보 행에서 세그먼트 버튼과 높이를 맞춘다
        btn.setFixedSize(scaled(40), METRICS.control_height)
        # 키보드 접근성을 위해 포커스를 허용한다(spec §6.1)
        btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setAccessibleName(accessible_name)
        btn.setToolTip(accessible_name)
        # 아이콘을 기본으로, SVG가 없으면 텍스트로 동작을 설명한다(§10).
        icon = load_icon(icon_name)
        if icon is not None:
            btn.setIcon(icon)
            btn.setIconSize(QSize(METRICS.icon_small, METRICS.icon_small))
            btn.setText("")
        return btn

    def value(self) -> int:
        return self._value

    def set_value(self, v: int) -> None:
        v = max(self._min, min(self._max, v))
        self._label.setText(str(v))
        if v != self._value:
            self._value = v
            self.changed.emit(v)


class Card(QFrame):
    """통계 요약 카드: 제목 + 큰 값.

    표면은 `theme.py`의 `surface="summary-card"` 역할 기반 QSS로 채택한다.
    """

    def __init__(self, title: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        set_style_property(self, "surface", "summary-card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            METRICS.space_3, METRICS.space_2, METRICS.space_3, METRICS.space_2
        )
        layout.setSpacing(0)

        self._title = QLabel(title)
        set_style_property(self._title, "tone", "muted")
        self._title.setFont(font_for_role(self._title.font(), FontRole.CAPTION))
        self._value = QLabel(value)
        self._value.setFont(font_for_role(self._value.font(), FontRole.NUMERIC))

        layout.addWidget(self._title)
        layout.addWidget(self._value)

    def set_value(self, text: str) -> None:
        self._value.setText(text)
