"""통합 설정 창 (계획 2, spec §6.1~§6.3).

네 범주(화면 및 접근성/성능/기록/계정 및 데이터)를 왼쪽 목록 + 오른쪽 옵션의
2열 구조로 제공한다. 표시 언어와 UI 크기를 제외한 설정은 즉시 적용한다. 계정·동기화
작업은 기존 ``ProfileRouter``/``SessionManager``에 시그널로 위임한다. 이 창은
인증 토큰이나 raw DB connection을 직접 소유하지 않는다(spec §6.3).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QSignalBlocker, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .._version import __version__
from ..app_settings import (
    UI_LANGUAGE_OPTIONS,
    AppSettings,
    ReduceMotion,
    ScoreInputMode,
    SettingsStore,
    UiLanguage,
    apply_preferences,
    effective_reduce_motion,
)
from ..i18n import mode_display_name, tr_text
from ..models import GameMode
from ..paths import (
    PRIVACY_POLICY_URL,
    TERMS_OF_SERVICE_URL,
    third_party_notices_path,
)
from ..remote.settings_sync import SettingsSyncClient, SettingsSyncError
from ..settings import DEFAULT_MODE_LAST_USED, ModeSettings, resolve_preferred_mode
from .focus import restrict_focus_to_pointer
from .result_view import set_result_motion_enabled
from .theme import (
    METRICS,
    FontRole,
    ThemeController,
    ThemeMode,
    font_for_role,
    scaled,
    set_style_property,
)
from .widgets import SingleSelect

THEME_OPTIONS = [("system", "시스템"), ("light", "밝게"), ("dark", "어둡게")]
ACCENT_OPTIONS = [
    ("blue", "파랑"),
    ("indigo", "남색"),
    ("teal", "청록"),
    ("magenta", "자홍"),
    ("amber", "주황"),
]
UI_SCALE_OPTIONS = [
    ("0.75", "75%"),
    ("0.8", "80%"),
    ("0.9", "90%"),
    ("1.0", "100%"),
    ("1.1", "110%"),
    ("1.25", "125%"),
    ("1.5", "150%"),
]
REDUCE_MOTION_OPTIONS = [("system", "시스템"), ("off", "끔"), ("on", "켬")]
SCORE_INPUT_MODE_OPTIONS = [
    ("delta", "변동폭만 입력"),
    ("direct", "변화한 점수 직접 입력"),
]
DEFAULT_MODE_LAST_USED_LABEL = "이전 모드 기억"


def _localize_options(options: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [(key, tr_text(label)) for key, label in options]


def _default_mode_options(
    modes: list[GameMode],
    *,
    language: UiLanguage | str | None = None,
) -> list[tuple[str, str]]:
    """예약된 이전 모드 항목과 중복되는 캐시 모드는 선택지에서 제외한다.

    한국어 원문(``DEFAULT_MODE_LAST_USED_LABEL``) 비교와 표시 번역을 분리하여
    언어를 바꾸더라도 레거시 캐시 항목 중복 제거 동작을 그대로 유지한다.
    """
    translated_last_used = tr_text(DEFAULT_MODE_LAST_USED_LABEL, language=language)
    options = [(DEFAULT_MODE_LAST_USED, translated_last_used)]
    for mode in modes:
        mode_id = mode.id
        label = mode.display_name
        if (
            mode_id == DEFAULT_MODE_LAST_USED
            or label == DEFAULT_MODE_LAST_USED_LABEL
            or label == translated_last_used
        ):
            continue
        options.append((mode_id, mode_display_name(label, language=language)))
    return options


class SettingsWindow(QDialog):
    """통합 설정 창. 설정 적용은 즉시, 계정·동기화는 시그널로 위임한다."""

    # 계정 및 데이터 범주 (기존 AccountDialog 시그널 흡수, spec §6.3)
    login_requested = Signal()
    logout_requested = Signal()
    sync_requested = Signal()
    conflicts_requested = Signal()
    export_requested = Signal()
    sign_out_all_requested = Signal()
    delete_account_requested = Signal()
    app_reset_requested = Signal()
    update_requested = Signal()
    # 메모 표시 여부를 메인 창(상세 폼/통계 표)에 전달한다.
    memo_enabled_changed = Signal(bool)
    low_spec_changed = Signal(bool)
    # 점수/레이팅 입력 방식을 메인 창(상세 폼)에 전달한다.
    score_input_mode_changed = Signal(str)

    def __init__(
        self,
        store: SettingsStore,
        theme: ThemeController | None,
        mode_settings: ModeSettings | None,
        *,
        sync_client: SettingsSyncClient | None = None,
        access_token: Callable[[], str | None] | None = None,
        profile_name: str,
        status_text: str,
        registered: bool,
        conflict_count: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._theme = theme
        self._sync_client = sync_client
        self._access_token = access_token
        self._registered = registered
        self._status_text = status_text
        self._conflict_count = conflict_count
        self._settings = store.load()
        self._mode_settings = mode_settings

        self.setWindowTitle(tr_text("설정"))
        self.setMinimumSize(scaled(620), scaled(520))
        self.resize(scaled(680), scaled(620))

        root = QVBoxLayout(self)
        root.setContentsMargins(
            METRICS.space_4, METRICS.space_4, METRICS.space_4, METRICS.space_4
        )
        root.setSpacing(METRICS.space_3)

        body = QHBoxLayout()
        body.setSpacing(METRICS.space_4)

        self._nav = QListWidget()
        self._nav.setFixedWidth(scaled(160))
        self._nav.currentRowChanged.connect(self._on_nav_changed)
        body.addWidget(self._nav)

        self._page_scroll = QScrollArea()
        self._page_scroll.setWidgetResizable(True)
        self._page_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._stack = QStackedWidget()
        self._page_scroll.setWidget(self._stack)
        body.addWidget(self._page_scroll, 1)
        root.addLayout(body, 1)

        self._pages: dict[int, QWidget] = {}
        self._builders = (
            self._build_appearance_page,
            self._build_performance_page,
            self._build_recording_page,
            lambda: self._build_account_page(profile_name, self._status_text),
        )
        for title in ("화면 및 접근성", "성능", "기록", "계정 및 데이터"):
            self._nav.addItem(QListWidgetItem(tr_text(title)))
        self._default_mode: SingleSelect | None = None

        footer = QHBoxLayout()
        reset_btn = QPushButton(tr_text("설정 초기화"))
        reset_btn.setAccessibleName(tr_text("앱 설정을 기본값으로 되돌리기"))
        reset_btn.clicked.connect(self._reset_settings)
        footer.addWidget(reset_btn)

        app_reset_btn = QPushButton(tr_text("앱 초기화"))
        app_reset_btn.setProperty("role", "danger")
        app_reset_btn.setAccessibleName(
            tr_text("설정과 이 기기에 저장된 모든 앱 데이터 삭제하기")
        )
        app_reset_btn.clicked.connect(self._request_application_reset)
        footer.addWidget(app_reset_btn)
        update_btn = QPushButton(
            tr_text("업데이트 확인 ({version})", version=__version__)
        )
        update_btn.clicked.connect(self.update_requested)
        footer.addWidget(update_btn)
        footer.addStretch(1)
        close_btn = QPushButton(tr_text("닫기"))
        close_btn.setProperty("role", "primary")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

        restrict_focus_to_pointer(self)
        self._nav.setCurrentRow(0)

    def prepare_reopen(
        self,
        status_text: str,
        conflict_count: int,
        sync_client: SettingsSyncClient | None,
    ) -> None:
        """Reuse device preferences but refresh the profile-specific pages on demand."""
        self._nav.setCurrentRow(0)
        self._page_scroll.verticalScrollBar().setValue(0)
        self._sync_client = sync_client
        self._status_text = status_text
        self._conflict_count = conflict_count
        self._default_mode = None
        for index in (2, 3):
            page = self._pages.pop(index, None)
            if page is not None:
                self._stack.removeWidget(page)
                page.deleteLater()
        settings = self._store.load()
        if settings != self._settings:
            self._settings = settings
            self._sync_widgets()

    # ----- 페이지 구성 -----
    def _build_appearance_page(self) -> QWidget:
        page = QWidget(self._stack)
        layout = QVBoxLayout(page)
        layout.setSpacing(METRICS.space_3)

        self._theme_select = SingleSelect(_localize_options(THEME_OPTIONS), parent=page)
        self._theme_select.setValue(self._settings.theme_mode.value)
        self._theme_select.changed.connect(self._on_theme_changed)
        layout.addLayout(
            self._option(
                tr_text("테마"),
                tr_text("밝게/어둡게 또는 시스템 설정을 따릅니다."),
                self._theme_select,
            )
        )

        self._accent_select = SingleSelect(
            _localize_options(ACCENT_OPTIONS), parent=page
        )
        self._accent_select.setValue(self._settings.accent_color)
        self._accent_select.changed.connect(self._on_accent_changed)
        layout.addLayout(
            self._option(
                tr_text("강조색"),
                tr_text("버튼·선택 등에 쓰이는 강조 색상입니다."),
                self._accent_select,
            )
        )

        self._ui_scale_select = SingleSelect(UI_SCALE_OPTIONS, parent=page)
        self._ui_scale_select.setValue(_ui_scale_key(self._settings.ui_scale))
        self._ui_scale_select.changed.connect(self._on_ui_scale_changed)
        layout.addLayout(
            self._option(
                tr_text("UI 크기"),
                tr_text(
                    "버튼·글자·아이콘·간격 등 모든 UI 요소를 같은 비율로 조정합니다. 다음 앱 실행부터 적용됩니다."
                ),
                self._ui_scale_select,
            )
        )

        self._motion_select = SingleSelect(
            _localize_options(REDUCE_MOTION_OPTIONS), parent=page
        )
        self._motion_select.setValue(self._settings.reduce_motion.value)
        self._motion_select.changed.connect(self._on_motion_changed)
        layout.addLayout(
            self._option(
                tr_text("애니메이션 감소"),
                tr_text("전적 입력 버튼의 확대 애니메이션을 줄입니다."),
                self._motion_select,
            )
        )

        self._language_select = SingleSelect(UI_LANGUAGE_OPTIONS, parent=page)
        self._language_select.setValue(self._settings.ui_language.value)
        self._language_select.changed.connect(self._on_language_changed)
        layout.addLayout(
            self._option(
                tr_text("언어"),
                tr_text("화면 표시 언어를 선택합니다. 다음 앱 실행부터 적용됩니다."),
                self._language_select,
            )
        )

        layout.addStretch(1)
        return page

    def _build_performance_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(METRICS.space_3)

        self._low_spec = QCheckBox(tr_text("저사양 모드"))
        self._low_spec.setChecked(self._settings.low_spec_mode)
        self._low_spec.toggled.connect(self._on_low_spec_changed)
        layout.addWidget(self._low_spec)
        hint = QLabel(
            tr_text(
                "애니메이션과 일부 시각 효과를 줄여 CPU·GPU 사용량을 낮춥니다. "
                "기록과 동기화 기능은 그대로 유지됩니다."
            )
        )
        set_style_property(hint, "tone", "muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addStretch(1)
        return page

    def _build_recording_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(METRICS.space_3)

        self._memo_check = QCheckBox(tr_text("메모 사용"))
        self._memo_check.setChecked(self._settings.memo_enabled)
        self._memo_check.toggled.connect(self._on_memo_changed)
        layout.addWidget(self._memo_check)
        memo_hint = QLabel(
            tr_text(
                "끄면 입력·기록 표의 메모가 숨겨집니다. 기존 메모는 삭제되지 않습니다."
            )
        )
        set_style_property(memo_hint, "tone", "muted")
        memo_hint.setWordWrap(True)
        layout.addWidget(memo_hint)

        if self._mode_settings is not None:
            modes = self._mode_settings.active_modes()
            options = _default_mode_options(modes)
            self._active_mode_ids = [key for key, _ in options]
            self._default_mode = SingleSelect(options)
            self._show_default_mode(self._mode_settings.default_mode)
            self._default_mode.changed.connect(self._on_default_mode_changed)
            layout.addLayout(
                self._option(
                    tr_text("기본 모드"),
                    tr_text("앱 시작 시 기록할 모드를 선택합니다."),
                    self._default_mode,
                )
            )

        self._score_input_mode_select = SingleSelect(
            _localize_options(SCORE_INPUT_MODE_OPTIONS)
        )
        self._score_input_mode_select.setValue(self._settings.score_input_mode.value)
        self._score_input_mode_select.changed.connect(self._on_score_input_mode_changed)
        layout.addLayout(
            self._option(
                tr_text("점수 입력 방식"),
                tr_text(
                    "변동폭만 입력: 점수 변화의 절댓값만 입력하면 승/패에 따라 자동으로 "
                    "더하거나 뺍니다. 변화한 점수 직접 입력: 경기 후 점수를 직접 입력합니다."
                ),
                self._score_input_mode_select,
            )
        )

        layout.addStretch(1)
        return page

    def _build_account_page(self, profile_name: str, status_text: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(METRICS.space_3)

        title = QLabel(tr_text(profile_name))
        set_style_property(title, "role", "title")
        layout.addWidget(title)

        status = QLabel(status_text)
        status.setWordWrap(True)
        layout.addWidget(status)

        sync_btn = QPushButton(tr_text("지금 동기화"))
        sync_btn.clicked.connect(self.sync_requested)
        layout.addWidget(sync_btn)

        if self._registered and self._conflict_count:
            conflicts_btn = QPushButton(
                tr_text("동기화 충돌 {count}건 해결", count=self._conflict_count)
            )
            conflicts_btn.clicked.connect(self.conflicts_requested)
            layout.addWidget(conflicts_btn)

        # 설정 동기화 (취향 설정만, 등록 프로필 + 온라인 전용)
        self._settings_upload_btn = QPushButton(tr_text("설정 업로드"))
        self._settings_upload_btn.clicked.connect(self._upload_settings)
        self._settings_download_btn = QPushButton(tr_text("설정 다운로드"))
        self._settings_download_btn.clicked.connect(self._download_settings)
        sync_available = self._registered and self._sync_client is not None
        if not sync_available:
            self._settings_upload_btn.setEnabled(False)
            self._settings_download_btn.setEnabled(False)
            note = QLabel(
                tr_text("설정 동기화는 로그인 후 사용할 수 있습니다.")
                if not self._registered
                else tr_text("온라인 연결이 필요합니다.")
            )
            set_style_property(note, "tone", "muted")
            layout.addWidget(note)
        layout.addWidget(self._settings_upload_btn)
        layout.addWidget(self._settings_download_btn)

        login_btn = QPushButton(
            tr_text("다른 계정으로 전환")
            if self._registered
            else tr_text("로그인 또는 회원가입")
        )
        login_btn.setProperty("role", "primary")
        login_btn.clicked.connect(self.login_requested)
        layout.addWidget(login_btn)

        if self._registered:
            logout_btn = QPushButton(tr_text("로그아웃"))
            logout_btn.clicked.connect(self.logout_requested)
            layout.addWidget(logout_btn)

            layout.addSpacing(METRICS.space_2)
            danger_header = QHBoxLayout()
            danger_header.setSpacing(METRICS.space_2)

            left_divider = QFrame()
            left_divider.setFixedHeight(METRICS.focus_width)
            set_style_property(left_divider, "role", "danger-divider")
            danger_header.addWidget(left_divider, 1)

            danger_title = QLabel(tr_text("위험 구역"))
            danger_title.setFont(font_for_role(danger_title.font(), FontRole.TITLE))
            set_style_property(danger_title, "role", "title")
            set_style_property(danger_title, "tone", "danger")
            danger_header.addWidget(danger_title)

            right_divider = QFrame()
            right_divider.setFixedHeight(METRICS.focus_width)
            set_style_property(right_divider, "role", "danger-divider")
            danger_header.addWidget(right_divider, 1)
            layout.addLayout(danger_header)

            sign_out_all_btn = QPushButton(tr_text("모든 기기에서 로그아웃"))
            sign_out_all_btn.setProperty("role", "danger")
            sign_out_all_btn.clicked.connect(self.sign_out_all_requested)
            layout.addWidget(sign_out_all_btn)

            export_btn = QPushButton(tr_text("내 데이터 내보내기"))
            export_btn.clicked.connect(self.export_requested)
            layout.addWidget(export_btn)

            delete_btn = QPushButton(tr_text("계정 삭제"))
            delete_btn.setProperty("role", "danger")
            delete_btn.clicked.connect(self.delete_account_requested)
            layout.addWidget(delete_btn)

        layout.addSpacing(METRICS.space_2)
        legal_header = QLabel(tr_text("서비스 및 법률 정책"))
        set_style_property(legal_header, "tone", "muted")
        layout.addWidget(legal_header)

        unofficial_notice = QLabel(
            tr_text(
                "MDLogger는 Yu-Gi-Oh! MASTER DUEL을 위한 비공식 전적 기록 및 통계 "
                "도구이며, KONAMI 또는 관련 권리자와 제휴·후원·승인 관계가 없습니다. "
                "Yu-Gi-Oh! MASTER DUEL 및 관련 명칭, 표장, 게임 자산에 관한 권리는 "
                "각 권리자에게 있습니다."
            )
        )
        unofficial_notice.setObjectName("settingsUnofficialNotice")
        unofficial_notice.setAccessibleName(tr_text("비공식 도구 및 권리 관계 안내"))
        unofficial_notice.setWordWrap(True)
        set_style_property(unofficial_notice, "tone", "muted")
        layout.addWidget(unofficial_notice)

        gpl_notice = QLabel(
            tr_text(
                "MDLogger는 GPL-3.0-or-later 라이선스로 배포되는 오픈소스 소프트웨어입니다."
            )
        )
        gpl_notice.setObjectName("settingsGplNotice")
        gpl_notice.setAccessibleName(tr_text("오픈소스 라이선스 안내"))
        gpl_notice.setWordWrap(True)
        set_style_property(gpl_notice, "tone", "muted")
        layout.addWidget(gpl_notice)

        legal_buttons = QHBoxLayout()
        legal_buttons.setSpacing(METRICS.space_2)
        privacy_btn = QPushButton(tr_text("개인정보 처리방침"))
        privacy_btn.setObjectName("settingsPrivacyLink")
        privacy_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(PRIVACY_POLICY_URL))
        )
        legal_buttons.addWidget(privacy_btn)

        terms_btn = QPushButton(tr_text("서비스 이용약관"))
        terms_btn.setObjectName("settingsTermsLink")
        terms_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(TERMS_OF_SERVICE_URL))
        )
        legal_buttons.addWidget(terms_btn)

        licenses_btn = QPushButton(tr_text("오픈소스 라이선스"))
        licenses_btn.setObjectName("settingsOpenSourceLicenses")
        licenses_btn.clicked.connect(self._open_third_party_notices)
        legal_buttons.addWidget(licenses_btn)
        layout.addLayout(legal_buttons)

        layout.addStretch(1)
        return page

    def _open_third_party_notices(self) -> None:
        notice_path = third_party_notices_path()
        if notice_path is None:
            QMessageBox.warning(
                self,
                tr_text("오픈소스 라이선스"),
                tr_text(
                    "오픈소스 라이선스 고지 파일을 찾을 수 없습니다. 앱을 다시 설치해 주세요."
                ),
            )
            return

        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(notice_path))):
            QMessageBox.warning(
                self,
                tr_text("오픈소스 라이선스"),
                tr_text(
                    "오픈소스 라이선스 고지 파일을 기본 문서 뷰어로 열 수 없습니다."
                ),
            )

    # ----- 내비게이션 -----
    def _on_nav_changed(self, row: int) -> None:
        if not 0 <= row < len(self._builders):
            return
        if row not in self._pages:
            page = self._builders[row]()
            restrict_focus_to_pointer(page)
            self._pages[row] = page
            self._stack.addWidget(page)
        self._stack.setCurrentWidget(self._pages[row])
        self._page_scroll.verticalScrollBar().setValue(0)

    # ----- 설정 변경 처리 (즉시 적용) -----
    def _on_theme_changed(self, value: str) -> None:
        self._settings = _replace(self._settings, theme_mode=ThemeMode(value))
        self._commit()

    def _on_accent_changed(self, value: str) -> None:
        self._settings = _replace(self._settings, accent_color=value)
        self._commit()

    def _on_ui_scale_changed(self, value: str) -> None:
        self._settings = _replace(self._settings, ui_scale=float(value))
        self._commit()

    def _on_motion_changed(self, value: str) -> None:
        self._settings = _replace(self._settings, reduce_motion=ReduceMotion(value))
        self._commit()

    def _on_language_changed(self, value: str) -> None:
        self._settings = _replace(self._settings, ui_language=UiLanguage(value))
        self._store.save(self._settings)

    def _on_low_spec_changed(self, checked: bool) -> None:
        self._settings = _replace(self._settings, low_spec_mode=checked)
        self._commit()

    def _on_memo_changed(self, checked: bool) -> None:
        self._settings = _replace(self._settings, memo_enabled=checked)
        self._commit()

    def _on_default_mode_changed(self, value: str) -> None:
        if self._mode_settings is not None:
            self._mode_settings.set_default_mode(value)

    def _show_default_mode(self, mode_id: str | None) -> None:
        if self._default_mode is None:
            return
        self._default_mode.setValue(
            resolve_preferred_mode(mode_id, self._active_mode_ids)
            or DEFAULT_MODE_LAST_USED
        )

    def _on_score_input_mode_changed(self, value: str) -> None:
        self._settings = _replace(
            self._settings, score_input_mode=ScoreInputMode(value)
        )
        self._commit()

    def _commit(self) -> None:
        self._store.save(self._settings)
        self._apply_theme()
        self._apply_motion()
        self.low_spec_changed.emit(self._settings.low_spec_mode)
        self.memo_enabled_changed.emit(self._settings.memo_enabled)
        self.score_input_mode_changed.emit(self._settings.score_input_mode.value)

    def _apply_theme(self) -> None:
        if self._theme is not None:
            self._theme.set_mode(self._settings.theme_mode)
            self._theme.set_accent(self._settings.accent_color)

    def _apply_motion(self) -> None:
        set_result_motion_enabled(not effective_reduce_motion(self._settings))

    # ----- 설정 초기화 -----
    def reset_to_defaults(self) -> None:
        """기본값을 저장하되 재시작이 필요한 설정은 현재 UI에 적용하지 않는다."""
        self._settings = AppSettings()
        self._sync_widgets()
        self._commit()

    def _reset_settings(self) -> None:
        # 전체 앱 초기화는 이미 프로필을 닫은 뒤 reset_to_defaults를 호출한다.
        if self._mode_settings is not None:
            self._mode_settings.set_default_mode(DEFAULT_MODE_LAST_USED)
            self._show_default_mode(DEFAULT_MODE_LAST_USED)
        self.reset_to_defaults()

    def _request_application_reset(self) -> None:
        confirmed = QMessageBox.warning(
            self,
            tr_text("앱 초기화"),
            tr_text(
                "이 앱이 관리하는 설정, 경기 기록, 프로필, 동기화 및 덱 캐시를 모두 삭제합니다.\n\n"
                "현재 및 앱이 기억하는 로그인 정보도 제거되며 시작 화면으로 돌아갑니다.\n"
                "서버에 저장된 계정과 데이터, 현재 데이터 폴더 외부 파일은 삭제되지 않습니다.\n\n"
                "계속하시겠습니까?"
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if confirmed == QMessageBox.StandardButton.Yes:
            self.app_reset_requested.emit()

    def _sync_widgets(self) -> None:
        self._theme_select.setValue(self._settings.theme_mode.value)
        self._accent_select.setValue(self._settings.accent_color)
        self._ui_scale_select.setValue(_ui_scale_key(self._settings.ui_scale))
        self._motion_select.setValue(self._settings.reduce_motion.value)
        self._language_select.setValue(self._settings.ui_language.value)
        if 1 in self._pages:
            with QSignalBlocker(self._low_spec):
                self._low_spec.setChecked(self._settings.low_spec_mode)
        if 2 in self._pages:
            with QSignalBlocker(self._memo_check):
                self._memo_check.setChecked(self._settings.memo_enabled)
            self._score_input_mode_select.setValue(
                self._settings.score_input_mode.value
            )

    # ----- 설정 동기화 -----
    def _upload_settings(self) -> None:
        client = self._sync_client
        token = self._token()
        if client is None or token is None:
            return
        preferences = self._preferences()
        try:
            client.upload(preferences, token)
        except SettingsSyncError as error:
            self._show_sync_error(tr_text("설정 업로드 실패"), error)
            return
        self._show_sync_info(
            tr_text("설정 업로드 완료"), tr_text("취향 설정을 업로드했습니다.")
        )

    def _download_settings(self) -> None:
        client = self._sync_client
        token = self._token()
        if client is None or token is None:
            return
        try:
            preferences = client.download(token)
        except SettingsSyncError as error:
            self._show_sync_error(tr_text("설정 다운로드 실패"), error)
            return
        if preferences is None:
            self._show_sync_info(
                tr_text("설정 다운로드"), tr_text("서버에 저장된 설정이 없습니다.")
            )
            return
        self._apply_downloaded_preferences(preferences)
        self._show_sync_info(
            tr_text("설정 다운로드 완료"), tr_text("취향 설정을 적용했습니다.")
        )

    def _preferences(self) -> dict[str, Any]:
        return {
            "theme_mode": self._settings.theme_mode.value,
            "accent_color": self._settings.accent_color,
            "memo_enabled": self._settings.memo_enabled,
            "default_mode": (
                self._mode_settings.default_mode or DEFAULT_MODE_LAST_USED
                if self._mode_settings is not None
                else DEFAULT_MODE_LAST_USED
            ),
            "score_input_mode": self._settings.score_input_mode.value,
        }

    def _apply_downloaded_preferences(self, preferences: dict[str, Any]) -> None:
        updated, default_mode = apply_preferences(self._settings, preferences)
        if updated != self._settings:
            self._settings = updated
            self._sync_widgets()
            self._commit()
        if (
            default_mode is not None
            and self._mode_settings is not None
            and default_mode != self._mode_settings.default_mode
        ):
            self._mode_settings.set_default_mode(default_mode)
            self._show_default_mode(default_mode)

    def _token(self) -> str | None:
        if self._access_token is None:
            return None
        return self._access_token()

    def _show_sync_error(self, title: str, error: SettingsSyncError) -> None:
        status = error.status
        if error.kind == "network":
            message = "설정 서버에 연결하지 못했습니다. 인터넷 연결을 확인한 뒤 다시 시도해 주세요."
        elif error.kind == "response":
            message = "설정 서버가 올바른 응답을 보내지 않았습니다. 앱이 최신 버전인지 확인한 뒤 다시 시도해 주세요."
        elif status == 401:
            message = "로그인 상태를 확인할 수 없습니다. 다시 로그인한 뒤 설정을 동기화해 주세요."
        elif status == 403:
            message = "이 계정에는 설정을 동기화할 권한이 없습니다. 사용 중인 계정을 확인해 주세요."
        elif status == 429 or (status is not None and 500 <= status < 600):
            message = "지금은 설정 서버가 요청을 처리할 수 없습니다. 잠시 후 다시 시도해 주세요."
        else:
            message = "서버가 설정 동기화 요청을 받아들이지 않았습니다. 앱이 최신 버전인지 확인해 주세요."
        QMessageBox.warning(self, title, tr_text(message))

    def _show_sync_info(self, title: str, message: str) -> None:
        QMessageBox.information(self, title, message)

    # ----- 헬퍼 -----
    @staticmethod
    def _option(name: str, description: str, widget: QWidget) -> QVBoxLayout:
        layout = QVBoxLayout()
        layout.setSpacing(METRICS.space_1)
        label = QLabel(name)
        label.setFont(font_for_role(label.font(), FontRole.LABEL))
        layout.addWidget(label)
        layout.addWidget(widget)
        hint = QLabel(description)
        set_style_property(hint, "tone", "muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return layout


def _replace(settings: AppSettings, **updates: Any) -> AppSettings:
    """불변 ``AppSettings``의 일부 필드만 바꾼 새 값을 만든다."""
    values = {
        "theme_mode": settings.theme_mode,
        "accent_color": settings.accent_color,
        "ui_scale": settings.ui_scale,
        "low_spec_mode": settings.low_spec_mode,
        "reduce_motion": settings.reduce_motion,
        "memo_enabled": settings.memo_enabled,
        "score_input_mode": settings.score_input_mode,
        "ui_language": settings.ui_language,
    }
    values.update(updates)
    return AppSettings(**values)


def _ui_scale_key(scale: float) -> str:
    """float UI 배율을 선택 옵션의 문자열 키로 매핑한다."""
    for key, _label in UI_SCALE_OPTIONS:
        if abs(float(key) - scale) < 0.001:
            return key
    return "1.0"
