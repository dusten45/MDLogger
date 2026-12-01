"""관리자 전용 읽기 전용 경기 관측 조회 창."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html import escape
from math import ceil
from typing import TypedDict
from xml.etree import ElementTree

from PySide6.QtCore import (
    QAbstractTableModel,
    QDate,
    QDateTime,
    QModelIndex,
    QPersistentModelIndex,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QCloseEvent, QPainter, QPixmap, QTextOption
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTableView,
    QTabWidget,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from ..admin_records import (
    MAX_DATE_MONTHS,
    MAX_PAGE_OFFSET,
    PAGE_SIZE,
    AdminRecordsClient,
)
from ..enums import END_REASONS, RANK_TIERS, RESULTS, TURN_ORDERS
from .theme import METRICS, scaled, set_style_property

_MISSING = "미확인"
_DEFAULT_DAYS = 30
_LOW_SAMPLE = 30
_SVG_NS = "{http://www.w3.org/2000/svg}"
_PRIVATE_INPUT = (
    Qt.InputMethodHint.ImhSensitiveData | Qt.InputMethodHint.ImhNoPredictiveText
)
_ENVIRONMENTS = {"local": "로컬", "test": "시험", "production": "운영"}
_STANDING_KINDS = [
    ("rank", "랭크"),
    ("rating", "레이팅"),
    ("event_points", "이벤트 점수"),
]
_SOURCE_KINDS = [("registered", "회원"), ("guest", "게스트"), ("import", "가져오기")]
_VALUE_LABELS = {
    "result": dict(RESULTS),
    "turn_order": dict(TURN_ORDERS),
    "standing_kind": dict(_STANDING_KINDS),
    "source_kind": dict(_SOURCE_KINDS),
    "rank_tier_before": dict(RANK_TIERS),
    "rank_tier_after": dict(RANK_TIERS),
    "end_reason": dict(END_REASONS),
}
_RECORD_COLUMNS = (
    ("played_at_local", "현지 플레이 시각"),
    ("timezone_offset_minutes", "시간대 오프셋"),
    ("result", "결과"),
    ("turn_order", "선후공"),
    ("my_deck", "사용 덱"),
    ("opponent_deck", "상대 덱"),
)
_DETAIL_FIELDS = (
    ("observation_id", "관측 ID"),
    *_RECORD_COLUMNS,
    ("server_received_at", "서버 최초 수신 시각"),
    ("turns", "턴 수"),
    ("end_reason", "종료 사유"),
    ("play_context_id", "플레이 문맥 / 시즌 ID"),
    ("standing_kind", "성적 기준"),
    ("rank_tier_before", "경기 전 랭크 티어"),
    ("rank_division_before", "경기 전 랭크 단계"),
    ("rank_tier_after", "경기 후 랭크 티어"),
    ("rank_division_after", "경기 후 랭크 단계"),
    ("rating_before", "경기 전 레이팅"),
    ("rating_after", "경기 후 레이팅"),
    ("event_points_before", "경기 전 이벤트 점수"),
    ("event_points_after", "경기 후 이벤트 점수"),
    ("event_id", "이벤트 ID"),
    ("event_stage_id", "이벤트 단계 ID"),
    ("environment_version_id", "환경 버전"),
    ("deck_catalog_version_id", "덱 목록 버전"),
    ("source_kind", "저장된 출처"),
    ("client_version", "클라이언트 버전"),
    ("payload_version", "데이터 형식 버전"),
)
_SUMMARY_FIELDS = (
    ("total", "유효 관측"),
    ("contributors", "가명 기여자"),
    ("wins", "승"),
    ("losses", "패"),
    ("unknown_results", "결과 미확인"),
    ("first_games", "선공"),
    ("second_games", "후공"),
    ("missing_turn_order", "선후공 미확인"),
    ("missing_my_deck", "사용 덱 미확인"),
    ("missing_opponent_deck", "상대 덱 미확인"),
    ("missing_context", "문맥 미확인"),
    ("missing_environment", "환경 미확인"),
    ("missing_timezone", "시간대 오프셋 미확인"),
    ("withdrawn", "철회로 제외"),
    ("max_contributor_games", "한 가명 기여자의 최대 관측"),
)
_GROUP_COLUMNS = {
    "my_deck": (("my_deck", "사용 덱"),),
    "opponent_deck": (("opponent_deck", "상대 덱"),),
    "matchup": (
        ("my_deck", "사용 덱"),
        ("opponent_deck", "상대 덱"),
        ("turn_order", "선후공"),
    ),
}
_STAT_COLUMNS = (
    ("games", "관측"),
    ("share", "관측 비중"),
    ("win_rate", "승률 (승 / 승패)"),
    ("contributors", "가명 기여자"),
    ("max_contributor_games", "한 기여자 최대"),
    ("sample", "표본 주의"),
)

type _Row = dict[str, object]
type _Columns = tuple[tuple[str, str], ...]
type _Filters = dict[str, str | int | None]
type _Index = QModelIndex | QPersistentModelIndex


class _Results(TypedDict):
    rows: list[_Row]
    summary: dict[str, int]
    matchups: list[_Row]
    has_more: bool
    request_id: str


@dataclass(frozen=True, slots=True)
class _Query:
    filters: _Filters
    offset: int
    newest_first: bool


def _label(text: str = "", *, tone: str | None = None) -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if tone:
        label.setProperty("tone", tone)
    return label


def _totp_qr_pixmap(svg: str, device_ratio: float) -> QPixmap | None:
    """일반 SVG를 렌더링하지 않고 GoTrue 응답의 격자 사각형만 그린다."""
    # SVGo includes a comment, but DTDs and entity declarations are not needed.
    if not svg or len(svg) > 2_000_000 or re.search(r"<!(DOCTYPE|ENTITY)\b", svg):
        return None
    try:
        root = ElementTree.fromstring(svg)
        if root.tag != _SVG_NS + "svg" or not len(root):
            return None
        width = int(root.attrib["width"])
        block = int(root[0].attrib["width"])
        if not 0 < block <= 100 or width != int(root.attrib["height"]) or width % block:
            return None
        grid = width // block
        # QR 버전 규격과 바깥쪽 4칸씩의 흰 여백을 유지한다.
        if not 29 <= grid <= 185 or grid % 4 != 1 or len(root) > (grid - 8) ** 2:
            return None
        dark: list[tuple[int, int]] = []
        for rect in root:
            if (
                rect.tag != _SVG_NS + "rect"
                or len(rect)
                or int(rect.attrib["width"]) != block
                or int(rect.attrib["height"]) != block
            ):
                return None
            column, x_remainder = divmod(int(rect.attrib["x"]), block)
            row, y_remainder = divmod(int(rect.attrib["y"]), block)
            if (
                x_remainder
                or y_remainder
                or not (4 <= column < grid - 4 and 4 <= row < grid - 4)
            ):
                return None
            style = rect.attrib["style"]
            if style == "fill:black;stroke:none":
                dark.append((column, row))
            elif style != "fill:white;stroke:none":
                return None
    except (ElementTree.ParseError, KeyError, ValueError):
        return None
    if not dark:
        return None

    pixels = max(2, round(scaled(384) * device_ratio) // grid)
    side = grid * pixels
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.GlobalColor.white)
    painter = QPainter(pixmap)
    try:
        for column, row in dark:
            painter.fillRect(
                column * pixels, row * pixels, pixels, pixels, Qt.GlobalColor.black
            )
    finally:
        painter.end()
    pixmap.setDevicePixelRatio(device_ratio)
    return pixmap


def _button(text: str, *, primary: bool = False) -> QPushButton:
    button = QPushButton(text)
    button.setProperty("role", "primary" if primary else "secondary")
    button.setMinimumHeight(
        METRICS.control_height_primary if primary else METRICS.control_height
    )
    return button


def _plain_panel(name: str) -> QPlainTextEdit:
    panel = QPlainTextEdit()
    panel.setAccessibleName(name)
    panel.setReadOnly(True)
    panel.setUndoRedoEnabled(False)
    panel.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    return panel


def _display(key: str, value: object) -> str:
    if value is None or value == "":
        return _MISSING
    if isinstance(value, int):
        if key == "timezone_offset_minutes":
            hours, minutes = divmod(abs(value), 60)
            sign = "-" if value < 0 else "+"
            return f"UTC{sign}{hours:02d}:{minutes:02d}"
        return f"{value:,}"
    text = str(value)
    return _VALUE_LABELS.get(key, {}).get(text, text)


def _win_rate(wins: int, losses: int) -> str:
    known = wins + losses
    if not known:
        return "산출 불가 (0 / 0)"
    return f"{wins / known:.1%} ({wins:,} / {known:,})"


class _TableModel(QAbstractTableModel):
    def __init__(self, columns: _Columns, parent: QWidget) -> None:
        super().__init__(parent)
        self._columns = columns
        self._rows: list[_Row] = []

    def replace(self, rows: list[_Row], *, columns: _Columns | None = None) -> None:
        self.beginResetModel()
        self._rows = rows
        if columns is not None:
            self._columns = columns
        self.endResetModel()

    def row(self, index: _Index) -> _Row | None:
        if index.isValid() and 0 <= index.row() < len(self._rows):
            return self._rows[index.row()]
        return None

    def rowCount(self, parent: _Index = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: _Index = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._columns)

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> str | None:
        if (
            role == Qt.ItemDataRole.DisplayRole
            and orientation == Qt.Orientation.Horizontal
        ):
            if 0 <= section < len(self._columns):
                return self._columns[section][1]
        return None

    def data(
        self, index: _Index, role: int = Qt.ItemDataRole.DisplayRole
    ) -> str | None:
        if role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return None
        row = self.row(index)
        if row is None or not 0 <= index.column() < len(self._columns):
            return None
        key, _ = self._columns[index.column()]
        text = _display(key, row.get(key))
        if role == Qt.ItemDataRole.ToolTipRole:
            # 툴팁은 HTML로 해석되므로 값 안의 태그를 문자 그대로 표시한다.
            text = escape(text).replace("\n", "<br>")
            return f"<qt>{text}</qt>"
        return text


def _table(name: str, model: _TableModel) -> QTableView:
    view = QTableView()
    view.setAccessibleName(name)
    view.setModel(model)
    view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
    view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
    view.setAlternatingRowColors(True)
    view.setWordWrap(False)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(METRICS.control_height_small)
    view.horizontalHeader().setStretchLastSection(True)
    return view


class _TextFilter(QWidget):
    """정확한 문자열 일치, 결측만 조회, 또는 필터 생략을 구분한다."""

    def __init__(self, name: str) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(METRICS.space_2)
        self.text = QLineEdit()
        self.text.setAccessibleName(name)
        self.text.setInputMethodHints(_PRIVATE_INPUT)
        self.text.setPlaceholderText("정확한 값 또는 빈칸(전체)")
        self.kind = QComboBox()
        self.kind.setAccessibleName(f"{name} 일치 조건")
        self.kind.addItems(["값 입력", _MISSING])
        self.kind.currentIndexChanged.connect(
            lambda index: self.text.setEnabled(index == 0)
        )
        layout.addWidget(self.text, 1)
        layout.addWidget(self.kind)

    def value(self) -> str | None:
        return None if self.kind.currentIndex() == 1 else self.text.text()

    def reset(self) -> None:
        self.text.setText("")
        self.kind.setCurrentIndex(0)


class AdminRecordsWindow(QMainWindow):
    """관리자 세션과 경기 관측을 메모리에서만 다룬다."""

    def __init__(self, client: AdminRecordsClient) -> None:
        super().__init__()
        self._client = client
        self._stage = ""
        self._focus_pending = True
        self._auto_query = False
        self._signing_out = False
        self._enrollment_requested = False
        self._pending: _Query | None = None
        self._applied: _Query | None = None
        self._has_more = False
        self._matchups: list[_Row] = []
        self._total: int | None = None
        self._ready_timer = QTimer(self)
        self._ready_timer.setSingleShot(True)
        self._ready_timer.timeout.connect(self._query_on_ready)

        self.setWindowTitle("MDLogger 관리자: 경기 기록 조회")
        self.resize(scaled(1090), scaled(770))
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(*(METRICS.space_4,) * 4)
        layout.setSpacing(METRICS.space_3)
        header = QHBoxLayout()
        title = _label("경기 기록 조회")
        title.setProperty("role", "title")
        self._logout = _button("로그아웃")
        self._logout.clicked.connect(self._sign_out)
        header.addWidget(title, 1)
        header.addWidget(self._logout)
        layout.addLayout(header)

        environment = _ENVIRONMENTS.get(client.environment, "미확인 환경")
        target = _label(f"연결 대상: [{environment}] {client.base_url}")
        target.setAccessibleName("서버 환경 및 연결 대상")
        layout.addWidget(target)
        self._session_label = _label(tone="muted")
        self._session_label.setAccessibleName("관리자 세션 상태")
        layout.addWidget(self._session_label)

        self._stack = QStackedWidget()
        self._auth = self._build_auth()
        self._workspace = self._build_workspace()
        self._stack.addWidget(self._auth)
        self._stack.addWidget(self._workspace)
        layout.addWidget(self._stack, 1)
        self._status = _label()
        self._status.setAccessibleName("작업 상태")
        layout.addWidget(self._status)
        self.setCentralWidget(central)

        self._reset_filters()
        client.changed.connect(self._sync)
        client.failed.connect(self._failed)
        client.enrollment_ready.connect(self._show_enrollment)
        client.results_ready.connect(self._results_ready)
        self._sync()

    def _build_auth(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        auth = QWidget()
        layout = QVBoxLayout(auth)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.addStretch(1)
        card = QWidget()
        card.setProperty("surface", "card")
        card.setMaximumWidth(scaled(560))
        fields = QVBoxLayout(card)
        fields.setContentsMargins(*(METRICS.space_4,) * 4)
        fields.setSpacing(METRICS.space_2)
        self._auth_hint = _label()
        fields.addWidget(self._auth_hint)

        self._credentials = QWidget()
        form = QFormLayout(self._credentials)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(METRICS.space_2)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._email = QLineEdit()
        self._email.setAccessibleName("관리자 이메일")
        self._email.setInputMethodHints(
            _PRIVATE_INPUT | Qt.InputMethodHint.ImhEmailCharactersOnly
        )
        self._password = QLineEdit()
        self._password.setAccessibleName("비밀번호")
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.returnPressed.connect(self._sign_in)
        self._email.returnPressed.connect(self._password.setFocus)
        self._login = _button("로그인", primary=True)
        self._login.clicked.connect(self._sign_in)
        form.addRow("관리자 이메일", self._email)
        form.addRow("비밀번호", self._password)
        form.addRow(self._login)
        fields.addWidget(self._credentials)

        self._enroll_button = _button("인증 앱 등록", primary=True)
        self._enroll_button.clicked.connect(self._enroll)
        fields.addWidget(self._enroll_button)
        self._qr = QLabel()
        self._qr.setAccessibleName("인증 앱 등록 QR 코드")
        self._qr.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        fields.addWidget(self._qr, alignment=Qt.AlignmentFlag.AlignHCenter)
        self._qr.hide()
        self._secret = _label()
        self._secret.setAccessibleName("인증 앱 수동 설정 키")
        self._secret.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        fields.addWidget(self._secret)
        self._secret.hide()
        self._verification = QWidget()
        form = QFormLayout(self._verification)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(METRICS.space_2)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._code = QLineEdit()
        self._code.setAccessibleName("인증 코드")
        self._code.setInputMethodHints(
            _PRIVATE_INPUT | Qt.InputMethodHint.ImhDigitsOnly
        )
        self._code.returnPressed.connect(self._verify)
        self._verify_button = _button("코드 확인", primary=True)
        self._verify_button.clicked.connect(self._verify)
        form.addRow("인증 코드", self._code)
        form.addRow(self._verify_button)
        fields.addWidget(self._verification)

        layout.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(2)
        scroll.setWidget(auth)
        return scroll

    def _build_workspace(self) -> QWidget:
        workspace = QWidget()
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(METRICS.space_2)
        period = _label(
            f"기록자의 현지 플레이 날짜 기준 · 시작일과 종료일 포함 · 최대 {MAX_DATE_MONTHS}개월"
        )
        layout.addWidget(period)
        dates = QHBoxLayout()
        self._start = self._add_date(dates, "시작일")
        self._end = self._add_date(dates, "종료일")
        self._order = QComboBox()
        self._order.setAccessibleName("플레이 시각 정렬")
        self._order.addItems(["최신순", "오래된순"])
        dates.addWidget(self._order)
        dates.addStretch(1)
        layout.addLayout(dates)

        actions = QHBoxLayout()
        self._search = _button("조회", primary=True)
        self._search.clicked.connect(self._search_records)
        self._reset = _button("필터 초기화")
        self._reset.clicked.connect(self._reset_filters)
        self._cancel_button = _button("조회 취소")
        self._cancel_button.clicked.connect(self._cancel_query)
        actions.addWidget(self._search)
        actions.addWidget(self._reset)
        actions.addWidget(self._cancel_button)
        actions.addStretch(1)
        layout.addLayout(actions)

        self._last_query = _label("마지막 성공 조회: 없음", tone="muted")
        self._last_query.setAccessibleName("마지막 성공 조회 시각")
        layout.addWidget(self._last_query)
        self._tabs = QTabWidget()
        self._tabs.setAccessibleName("기록 및 분석 탭")
        self._records = self._build_records()
        self._tabs.addTab(self._records, "기록 목록")
        self._summary = _plain_panel("조회 조건 전체 요약")
        self._tabs.addTab(self._summary, "요약")
        self._tabs.addTab(self._build_matchups(), "덱·매치업")
        self._filters_tab = self._build_filters()
        self._tabs.addTab(self._filters_tab, "상세 필터")
        layout.addWidget(self._tabs, 1)
        return workspace

    @staticmethod
    def _add_date(layout: QHBoxLayout, name: str) -> QDateEdit:
        date = QDateEdit()
        date.setDisplayFormat("yyyy-MM-dd")
        date.setCalendarPopup(True)
        date.setAccessibleName(name)
        label = _label(name)
        label.setBuddy(date)
        layout.addWidget(label)
        layout.addWidget(date)
        return date

    def _build_records(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(METRICS.space_2)
        pages = QHBoxLayout()
        self._previous = _button("이전 페이지")
        self._previous.clicked.connect(lambda: self._page(-PAGE_SIZE))
        self._next = _button("다음 페이지")
        self._next.clicked.connect(lambda: self._page(PAGE_SIZE))
        self._page_label = _label(tone="muted")
        self._page_label.setAccessibleName("현재 페이지 및 관측 범위")
        pages.addWidget(self._previous)
        pages.addWidget(self._next)
        pages.addWidget(self._page_label, 1)

        self._records_model = _TableModel(_RECORD_COLUMNS, self)
        self._records_view = _table("경기 관측 목록", self._records_model)
        header = self._records_view.horizontalHeader()
        for column in range(4):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self._records_view.selectionModel().currentChanged.connect(self._select_record)
        self._detail = _plain_panel("선택한 경기 관측 상세")
        self._detail.setPlaceholderText("관측 상세를 보려면 목록에서 행을 선택하세요.")
        split = QSplitter(Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)
        split.addWidget(self._records_view)
        split.addWidget(self._detail)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        split.setSizes([scaled(260), scaled(110)])
        layout.addLayout(pages)
        layout.addWidget(split, 1)
        return panel

    def _build_matchups(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(METRICS.space_2)
        self._group = QComboBox()
        self._group.setAccessibleName("덱 및 매치업 집계 기준")
        self._group.addItem("사용 덱별 (선후공 합계)", "my_deck")
        self._group.addItem("상대 덱별 (선후공 합계)", "opponent_deck")
        self._group.addItem("매치업·선후공별", "matchup")
        layout.addWidget(self._group)
        self._group_status = _label(tone="muted")
        layout.addWidget(self._group_status)
        self._matchups_model = _TableModel(
            _GROUP_COLUMNS["my_deck"] + _STAT_COLUMNS, self
        )
        self._matchups_view = _table("덱 및 매치업 집계", self._matchups_model)
        self._group.currentIndexChanged.connect(self._show_matchups)
        layout.addWidget(self._matchups_view, 1)
        caveat = _label(
            "경기 수가 많은 집단을 서버 한도 내에서 표시합니다. 비중은 전체 유효 관측 기준, "
            f"승률은 결과가 확인된 승·패만 포함합니다. {_LOW_SAMPLE}건 미만은 작은 표본입니다. "
            "자기 보고 관측이며 동일한 실제 경기의 중복이나 가져오기 여부를 모두 판별할 수 없습니다. "
            "가명 기여자는 실제 사람 수가 아니며, 승률은 티어 순위가 아닙니다.",
            tone="muted",
        )
        layout.addWidget(caveat)
        return panel

    def _build_filters(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setAccessibleName("상세 조회 조건")
        contents = QWidget()
        layout = QVBoxLayout(contents)
        layout.setSpacing(METRICS.space_2)
        layout.addWidget(
            _label(
                "조회 버튼을 눌러 조건을 적용하세요. 이전·다음은 마지막으로 적용한 조건을 사용합니다."
            )
        )
        form = QFormLayout()
        form.setSpacing(METRICS.space_2)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self._text_filters: dict[str, _TextFilter] = {}
        for key, label in (
            ("play_context_id", "플레이 문맥 / 시즌 ID"),
            ("environment_version", "환경 버전"),
            ("my_deck", "사용 덱"),
            ("opponent_deck", "상대 덱"),
        ):
            field = _TextFilter(label)
            field.text.returnPressed.connect(self._search_records)
            self._text_filters[key] = field
            caption = _label(label)
            caption.setBuddy(field.text)
            form.addRow(caption, field)

        self._choice_filters: dict[str, QComboBox] = {}
        for key, label, options in (
            ("standing_kind", "성적 기준", _STANDING_KINDS),
            ("source_kind", "저장된 출처", _SOURCE_KINDS),
            ("result", "승패", RESULTS),
            ("turn_order", "선후공", TURN_ORDERS),
            ("rank_tier", "경기 전 랭크 티어", RANK_TIERS),
        ):
            choice = QComboBox()
            choice.setAccessibleName(label)
            choice.addItem("전체")
            choice.addItem(_MISSING)
            for value, name in options:
                choice.addItem(name, value)
            self._choice_filters[key] = choice
            form.addRow(label, choice)

        self._number_filters: dict[str, QLineEdit] = {}
        for key, label in (
            ("rank_level", "경기 전 랭크 단계"),
            ("rating", "경기 전 레이팅"),
        ):
            inputs = QHBoxLayout()
            inputs.setSpacing(METRICS.space_2)
            for bound, name in (("min", "최솟값"), ("max", "최댓값")):
                field = QLineEdit()
                field.setAccessibleName(f"{label} {name}")
                field.setPlaceholderText(name)
                field.returnPressed.connect(self._search_records)
                self._number_filters[f"{key}_{bound}"] = field
                inputs.addWidget(field)
            form.addRow(label, inputs)
        layout.addLayout(form)
        layout.addWidget(
            _label(
                "저장된 출처는 가져오기나 중복 여부 전체를 뜻하지 않습니다.",
                tone="muted",
            )
        )
        layout.addStretch(1)
        scroll.setWidget(contents)
        return scroll

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self._status.setText(text)
        set_style_property(self._status, "tone", "danger" if error else None)

    def _sync(self) -> None:
        stage = self._client.stage
        busy = self._client.busy
        if stage != self._stage:
            previous, self._stage = self._stage, stage
            self._focus_pending = True
            self._password.setText("")
            self._code.setText("")
            if stage in ("signed_out", "ready"):
                self._email.setText("")
                self._clear_secret()
            if previous == "ready" or stage == "signed_out":
                self._clear_private_state()
            self._auto_query = stage == "ready"

            hints = {
                "signed_out": "조회 전용 관리자 계정으로 로그인하세요.",
                "enroll": "처음 사용하는 경우 인증 앱을 등록하세요.",
                "verify": "인증 앱에서 생성한 6자리 코드를 입력하세요.",
                "ready": "",
            }
            sessions = {
                "signed_out": "세션 없음 · 관리자 로그인이 필요합니다.",
                "enroll": "추가 인증 필요 · 인증 앱 등록",
                "verify": "추가 인증 필요 · 코드 확인",
                "ready": "관리자 인증 완료 · 읽기 전용",
            }
            self._auth_hint.setText(hints[stage])
            self._session_label.setText(sessions[stage])
            self._stack.setCurrentWidget(
                self._workspace if stage == "ready" else self._auth
            )
            self._credentials.setVisible(stage == "signed_out")
            self._enroll_button.setVisible(stage == "enroll")
            self._verification.setVisible(stage == "verify")

            if self._signing_out and stage == "signed_out":
                self._signing_out = False
                self._set_status("로그아웃했습니다.")
            elif previous == "ready":
                self._set_status(
                    "관리자 세션이 종료되었습니다. 다시 인증하세요.", error=True
                )
            elif stage != "signed_out":
                self._set_status("")

        self._logout.setVisible(stage != "signed_out" or busy)
        self._logout.setEnabled(not self._signing_out)
        for control in (
            self._email,
            self._password,
            self._login,
            self._enroll_button,
            self._code,
            self._verify_button,
        ):
            control.setEnabled(not busy and not self._signing_out)
        self._refresh_actions()

        if not busy and not self._signing_out:
            if self._focus_pending:
                self._focus_pending = False
                focus = {
                    "signed_out": self._email,
                    "enroll": self._enroll_button,
                    "verify": self._code,
                    "ready": self._start,
                }
                focus[stage].setFocus(Qt.FocusReason.OtherFocusReason)
            if self._auto_query:
                self._ready_timer.start(0)

    def _sign_in(self) -> None:
        if self._client.stage != "signed_out" or self._client.busy or self._signing_out:
            return
        email, password = self._email.text().strip(), self._password.text()
        if not email or not password:
            self._set_status("관리자 이메일과 비밀번호를 모두 입력하세요.", error=True)
            (self._password if email else self._email).setFocus()
            return
        self._password.setText("")
        self._set_status("관리자 계정을 확인하는 중입니다.")
        self._client.sign_in(email, password)

    def _enroll(self) -> None:
        if self._client.stage != "enroll" or self._client.busy or self._signing_out:
            return
        self._enrollment_requested = True
        self._set_status("인증 앱 설정을 준비하는 중입니다.")
        self._client.enroll()

    def _show_enrollment(self, secret: str, qr_code: str) -> None:
        if (
            self._enrollment_requested
            and self._client.stage == "verify"
            and not self._signing_out
        ):
            pixmap = _totp_qr_pixmap(qr_code, self._qr.devicePixelRatioF())
            if pixmap is not None:
                # Reserve the whole image, including its quiet zone, at fractional DPI.
                side = ceil(pixmap.deviceIndependentSize().width())
                self._qr.setFixedSize(QSize(side, side))
                self._qr.setPixmap(pixmap)
                self._qr.show()
                self._auth_hint.setText(
                    "인증 앱에서 QR 코드를 스캔한 뒤 6자리 코드를 입력하세요."
                )
            else:
                self._auth_hint.setText(
                    "인증 앱에 시간 기반 키를 수동으로 추가한 뒤 6자리 코드를 입력하세요."
                )
            self._secret.setText(f"수동 설정 키: {secret}")
            self._secret.show()
            self._enrollment_requested = False

    def _clear_secret(self) -> None:
        self._enrollment_requested = False
        self._qr.clear()
        self._qr.hide()
        self._secret.clear()
        self._secret.hide()

    def _verify(self) -> None:
        if self._client.stage != "verify" or self._client.busy or self._signing_out:
            return
        code = self._code.text()
        if not re.fullmatch(r"[0-9]{6}", code):
            self._set_status("인증 코드는 숫자 6자리여야 합니다.", error=True)
            self._code.setFocus()
            return
        self._code.setText("")
        self._set_status("인증 코드를 확인하는 중입니다.")
        self._client.verify(code)

    def _sign_out(self) -> None:
        self._signing_out = True
        self._clear_private_state()
        self._email.setText("")
        self._password.setText("")
        self._code.setText("")
        self._clear_secret()
        self._set_status("로그아웃 중입니다.")
        self._client.sign_out()
        if self._client.stage == "signed_out" and self._signing_out:
            self._signing_out = False
            self._set_status("로그아웃했습니다.")
        self._sync()

    def closeEvent(self, event: QCloseEvent) -> None:
        self._sign_out()
        super().closeEvent(event)

    def _reset_filters(self) -> None:
        today = QDate.currentDate()
        self._start.setDate(today.addDays(1 - _DEFAULT_DAYS))
        self._end.setDate(today)
        self._order.setCurrentIndex(0)
        for field in self._text_filters.values():
            field.reset()
        for choice in self._choice_filters.values():
            choice.setCurrentIndex(0)
        for number in self._number_filters.values():
            number.setText("")

    def _clear_results(self) -> None:
        QToolTip.hideText()
        self._applied = None
        self._has_more = False
        self._total = None
        self._records_model.replace([])
        self._detail.clear()
        self._summary.clear()
        self._matchups = []
        self._show_matchups()
        self._page_label.clear()

    def _clear_private_state(self) -> None:
        self._auto_query = False
        self._ready_timer.stop()
        self._pending = None
        self._clear_results()
        self._reset_filters()
        self._group.setCurrentIndex(0)
        self._tabs.setCurrentWidget(self._records)
        self._last_query.setText("마지막 성공 조회: 없음")

    def _query_on_ready(self) -> None:
        if self._auto_query and not self._client.busy:
            self._search_records()

    def _can_query(self) -> bool:
        return (
            self._client.stage == "ready"
            and not self._signing_out
            and not self._client.busy
            and self._pending is None
        )

    def _search_records(self) -> None:
        if not self._can_query():
            return
        self._auto_query = False
        filters = self._read_filters()
        if filters is not None:
            if self._tabs.currentWidget() == self._filters_tab:
                self._tabs.setCurrentWidget(self._records)
            self._request(_Query(filters, 0, self._order.currentIndex() == 0))

    def _read_filters(self) -> _Filters | None:
        self._start.interpretText()
        self._end.interpretText()
        start, end = self._start.date(), self._end.date()
        if not start <= end <= start.addMonths(MAX_DATE_MONTHS):
            self._set_status(
                f"종료일은 시작일과 같거나 시작일로부터 {MAX_DATE_MONTHS}개월 이내여야 합니다.",
                error=True,
            )
            self._end.setFocus()
            return None

        filters: _Filters = {
            "start_date": start.toString("yyyy-MM-dd"),
            "end_date": end.toString("yyyy-MM-dd"),
        }
        for key, field in self._text_filters.items():
            value = field.value()
            if value != "":
                filters[key] = value
        for key, choice in self._choice_filters.items():
            if choice.currentIndex() > 0:
                filters[key] = choice.currentData()

        numbers: dict[str, int] = {}
        for key, number in self._number_filters.items():
            text = number.text().strip()
            if not text:
                continue
            if (
                not re.fullmatch(r"[+-]?[0-9]{1,10}", text)
                or not -(2**31) <= int(text) < 2**31
            ):
                self._invalid_number(number, "정수 범위 안의 숫자를 입력하세요.")
                return None
            numbers[key] = int(text)
        for key in ("rank_level", "rating"):
            lower, upper = numbers.get(f"{key}_min"), numbers.get(f"{key}_max")
            if lower is not None and upper is not None and lower > upper:
                self._invalid_number(
                    self._number_filters[f"{key}_max"],
                    "최댓값은 최솟값 이상이어야 합니다.",
                )
                return None
        filters.update(numbers)
        return filters

    def _invalid_number(self, field: QLineEdit, message: str) -> None:
        self._tabs.setCurrentWidget(self._filters_tab)
        self._set_status(f"{field.accessibleName()}: {message}", error=True)
        field.setFocus()

    def _request(self, query: _Query) -> None:
        self._clear_results()
        self._pending = query
        self._set_status("서버에서 경기 관측을 조회하는 중입니다.")
        self._refresh_actions()
        self._client.query(query.filters.copy(), query.offset, query.newest_first)

    def _page(self, shift: int) -> None:
        query = self._applied
        if not self._can_query() or query is None or (shift > 0 and not self._has_more):
            return
        offset = query.offset + shift
        if 0 <= offset <= MAX_PAGE_OFFSET:
            self._request(_Query(query.filters, offset, query.newest_first))

    def _cancel_query(self) -> None:
        if self._pending is None or self._client.stage != "ready":
            return
        self._pending = None
        self._set_status("조회를 취소했습니다.")
        self._client.cancel()
        self._refresh_actions()

    def _refresh_actions(self) -> None:
        can_query = self._can_query()
        self._search.setEnabled(can_query)
        self._reset.setEnabled(can_query)
        self._cancel_button.setEnabled(
            self._pending is not None and not self._signing_out
        )
        offset = self._applied.offset if self._applied else 0
        self._previous.setEnabled(can_query and offset > 0)
        self._next.setEnabled(
            can_query and self._has_more and offset + PAGE_SIZE <= MAX_PAGE_OFFSET
        )

    def _failed(self, message: str) -> None:
        if self._client.stage != self._stage:
            self._sync()
        self._pending = None
        self._enrollment_requested = False
        self._password.setText("")
        self._code.setText("")
        self._set_status(f"오류: {message}", error=True)
        self._refresh_actions()
        if not self._client.busy and not self._signing_out:
            focus = {
                "signed_out": self._password if self._email.text() else self._email,
                "enroll": self._enroll_button,
                "verify": self._code,
            }.get(self._stage)
            if focus is not None:
                focus.setFocus(Qt.FocusReason.OtherFocusReason)

    def _results_ready(self, payload: _Results) -> None:
        query = self._pending
        if query is None or self._client.stage != "ready" or self._signing_out:
            return
        self._pending = None
        self._applied = query
        self._has_more = payload["has_more"]
        rows = [
            {key: row.get(key) for key, _ in _DETAIL_FIELDS} for row in payload["rows"]
        ]
        self._records_model.replace(rows)
        self._records_view.scrollToTop()
        self._select_record(QModelIndex())

        summary = payload["summary"]
        self._total = summary.get("total")
        start, end = query.filters["start_date"], query.filters["end_date"]
        lines = [f"적용 기간: {start} ~ {end} (기록자의 현지 날짜)", ""]
        lines.extend(
            f"{label}: {_display(key, summary.get(key))}"
            for key, label in _SUMMARY_FIELDS
        )
        lines.extend(
            [
                f"승률 (승 / 승패): {_win_rate(summary.get('wins', 0), summary.get('losses', 0))}",
                "",
                "철회된 관측은 집계와 목록에서 제외됩니다. 가명 기여자 수는 실제 사람 수가 아닙니다.",
                "이 통계는 서버에 수집된 자기 보고 표본입니다. 덱별 비중과 승률은 덱·매치업 탭에서 확인할 수 있습니다.",
            ]
        )
        self._summary.setPlainText("\n".join(lines))
        matchup_keys = (
            "grouping",
            "my_deck",
            "opponent_deck",
            "turn_order",
            "games",
            "wins",
            "losses",
            "contributors",
            "max_contributor_games",
        )
        self._matchups = [
            {key: row.get(key) for key in matchup_keys} for row in payload["matchups"]
        ]
        self._show_matchups()

        page = f"{query.offset // PAGE_SIZE + 1:,}쪽"
        if rows:
            page += f" · {query.offset + 1:,}~{query.offset + len(rows):,}번째 관측"
        if self._has_more and query.offset + PAGE_SIZE > MAX_PAGE_OFFSET:
            page += " · 조회 한도에 도달했습니다. 기간이나 필터를 좁히세요."
        self._page_label.setText(page)
        timestamp = QDateTime.currentDateTime().toString("yyyy-MM-dd HH:mm:ss")
        self._last_query.setText(f"마지막 성공 조회: {timestamp} (이 기기의 현지 시각)")
        if rows:
            self._set_status(f"조회 완료: {len(rows):,}건 표시 · {start} ~ {end}")
        else:
            self._set_status(
                "현재 페이지에 관측이 없습니다."
                if query.offset
                else "조회 조건에 맞는 관측이 없습니다."
            )
        self._refresh_actions()

    def _select_record(self, current: QModelIndex) -> None:
        row = self._records_model.row(current)
        self._detail.setPlainText(
            "\n".join(
                f"{label}: {_display(key, row.get(key))}"
                for key, label in _DETAIL_FIELDS
            )
            if row is not None
            else ""
        )

    def _show_matchups(self) -> None:
        group = self._group.currentData()
        rows = []
        for raw in self._matchups:
            if raw.get("grouping") != group:
                continue
            row = raw.copy()
            games, wins, losses = (row.get(key) for key in ("games", "wins", "losses"))
            if isinstance(games, int):
                row["share"] = (
                    f"{games / self._total:.1%}" if self._total else "산출 불가"
                )
                row["sample"] = "작은 표본" if games < _LOW_SAMPLE else "-"
            if isinstance(wins, int) and isinstance(losses, int):
                row["win_rate"] = _win_rate(wins, losses)
            rows.append(row)

        dimensions = _GROUP_COLUMNS[group]
        self._matchups_model.replace(rows, columns=dimensions + _STAT_COLUMNS)
        header = self._matchups_view.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        for column, (key, _) in enumerate(dimensions):
            if key in ("my_deck", "opponent_deck"):
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(False)
        if self._applied is None:
            self._group_status.setText("조회하면 집계를 표시합니다.")
        elif not rows:
            self._group_status.setText("이 기준으로 표시할 집계가 없습니다.")
        else:
            self._group_status.setText(f"서버가 반환한 집단 {len(rows):,}개")
