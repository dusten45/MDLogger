"""단계 6의 로그인·게스트 고지·계정 상태 UI."""

from __future__ import annotations

from enum import StrEnum
from html import escape

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QGuiApplication,
    QHideEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..decks import active_themes
from ..game_sync.models import SyncConflict
from ..i18n import (
    deck_display_name,
    end_reason_label,
    rank_tier_label,
    result_label,
    standing_kind_label,
    tr_text,
    turn_order_label,
)
from ..paths import PRIVACY_POLICY_URL, TERMS_OF_SERVICE_URL
from ..remote.games import PRIVATE_GAME_FIELDS
from .focus import allow_tab_focus
from .theme import METRICS, scaled, set_style_property


def _wrapped_label(
    text: str, width: int, *, role: str | None = None, tone: str | None = None
) -> QLabel:
    """주어진 폭에서 줄바꿈된 전체 문장이 잘리지 않는 최소 높이를 가진 라벨을 만든다."""

    label = QLabel(text)
    label.setWordWrap(True)
    if role is not None:
        label.setProperty("role", role)
    if tone is not None:
        label.setProperty("tone", tone)
    # QSS의 굵기·크기가 적용된 폰트로 높이를 계산해야 실제 표시와 일치한다.
    label.ensurePolished()
    label.setMinimumWidth(width)
    label.setMinimumHeight(label.heightForWidth(width))
    return label


class AuthMode(StrEnum):
    LOGIN = "login"
    SIGNUP = "signup"


class GuestRecordChoice(StrEnum):
    IMPORT = "import"
    KEEP = "keep"
    LATER = "later"


class AuthWindow(QWidget):
    """로그인·회원가입과 이메일 확인 안내를 제공하는 시작 창."""

    sign_in_requested = Signal(str, str)
    sign_up_requested = Signal(str, str)
    guest_requested = Signal()
    resend_requested = Signal(str)
    password_reset_requested = Signal(str)
    flow_cancelled = Signal()
    update_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._mode = AuthMode.LOGIN
        self._verification_email = ""
        self._online_pending = False
        self._startup_height_finalized = False
        self.setWindowTitle(tr_text("MDLogger · 계정"))
        self.setMinimumWidth(scaled(380))

        root = QVBoxLayout(self)
        root.setContentsMargins(
            METRICS.space_6, METRICS.space_6, METRICS.space_6, METRICS.space_6
        )
        root.setSpacing(METRICS.space_4)

        self._stack = QStackedWidget()
        self._form_page = self._build_form_page()
        self._form_scroll = QScrollArea()
        self._form_scroll.setWidgetResizable(True)
        self._form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._form_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._form_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._form_scroll.setWidget(self._form_page)

        self._verification_page: QWidget | None = None
        self._stack.addWidget(self._form_scroll)
        root.addWidget(self._stack)
        update_button = QPushButton(tr_text("업데이트 확인"))
        update_button.setProperty("role", "ghost")
        update_button.clicked.connect(self.update_requested)
        root.addWidget(update_button)
        self.resize(scaled(420), self._initial_auth_window_height())
        self.show_login()

    @property
    def has_pending_input(self) -> bool:
        return any(field.text() for field in self.findChildren(QLineEdit))

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._startup_height_finalized:
            return

        self._startup_height_finalized = True
        self.resize(self.width(), self._initial_auth_window_height())

    def _initial_auth_window_height(self) -> int:
        screen = self.screen() or QGuiApplication.primaryScreen()
        root_margin = METRICS.space_6 * 2
        form_height = max(
            scaled(680),
            self._form_page.minimumSizeHint().height() + root_margin + scaled(1),
        )
        if screen is None:
            return form_height

        frame_height = max(0, self.frameGeometry().height() - self.height())
        available_height = max(1, screen.availableGeometry().height() - frame_height)
        return min(form_height, available_height)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.flow_cancelled.emit()
        super().closeEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        if event.spontaneous():  # Minimizing a window keeps the current form.
            return
        # This window can outlive a profile. Reset the edit histories as well
        # as the visible text before a different user can open the form.
        self._show_password.setChecked(False)
        for field in (self._email, self._password, self._password_confirm):
            field.setText("")
        if self._verification_page is not None:
            self._verification_email = ""
            self._verification_text.clear()
            self._verification_status.clear()

    def _build_form_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(METRICS.space_2)

        self._title = QLabel()
        self._title.setProperty("role", "title")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title)

        intro = QLabel(tr_text("온라인 계정 또는 지속형 게스트로 시작할 수 있습니다."))
        intro.setProperty("tone", "muted")
        intro.setAlignment(Qt.AlignmentFlag.AlignCenter)
        intro.setWordWrap(True)
        layout.addWidget(intro)
        layout.addSpacing(METRICS.space_3)

        email_label = QLabel(tr_text("이메일"))
        self._email = QLineEdit()
        email_label.setBuddy(self._email)
        self._email.setObjectName("authEmail")
        self._email.setPlaceholderText("name@example.com")
        self._email.setAccessibleName(tr_text("이메일"))
        layout.addWidget(email_label)
        layout.addWidget(self._email)
        self._email_error = self._error_label()
        layout.addWidget(self._email_error)

        password_label = QLabel(tr_text("비밀번호"))
        self._password = QLineEdit()
        password_label.setBuddy(self._password)
        self._password.setObjectName("authPassword")
        self._password.setEchoMode(QLineEdit.EchoMode.Password)
        self._password.setAccessibleName(tr_text("비밀번호"))
        layout.addWidget(password_label)
        layout.addWidget(self._password)
        self._password_error = self._error_label()
        layout.addWidget(self._password_error)

        self._confirm_label = QLabel(tr_text("비밀번호 확인"))
        self._password_confirm = QLineEdit()
        self._confirm_label.setBuddy(self._password_confirm)
        self._password_confirm.setObjectName("authPasswordConfirm")
        self._password_confirm.setEchoMode(QLineEdit.EchoMode.Password)
        self._password_confirm.setAccessibleName(tr_text("비밀번호 확인"))
        layout.addWidget(self._confirm_label)
        layout.addWidget(self._password_confirm)
        self._confirm_error = self._error_label()
        layout.addWidget(self._confirm_error)

        self._show_password = QCheckBox(tr_text("비밀번호 표시"))
        self._show_password.toggled.connect(self._set_password_visible)
        layout.addWidget(self._show_password)

        self._signup_consents_widget = QWidget()
        consents_layout = QVBoxLayout(self._signup_consents_widget)
        consents_layout.setContentsMargins(0, METRICS.space_1, 0, 0)
        consents_layout.setSpacing(METRICS.space_1)

        self._age_consent = QCheckBox(tr_text("[필수] 만 14세 이상입니다"))
        self._age_consent.setObjectName("authAgeConsent")
        consents_layout.addWidget(self._age_consent)

        self._terms_consent = QCheckBox(tr_text("[필수] 서비스 이용약관에 동의합니다"))
        self._terms_consent.setObjectName("authTermsConsent")
        consents_layout.addWidget(self._terms_consent)

        self._privacy_consent = QCheckBox(
            tr_text("[필수] 개인정보 수집·이용 및 국외 이전에 동의합니다")
        )
        self._privacy_consent.setObjectName("authPrivacyConsent")
        consents_layout.addWidget(self._privacy_consent)

        self._consent_error = self._error_label()
        self._consent_error.setObjectName("authConsentError")
        consents_layout.addWidget(self._consent_error)

        self._signup_consents_widget.hide()
        layout.addWidget(self._signup_consents_widget)

        self._status = QLabel()
        self._status.setObjectName("authStatus")
        self._status.setWordWrap(True)
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)

        self._submit = QPushButton()
        self._submit.setObjectName("authSubmit")
        self._submit.setProperty("role", "primary")
        self._submit.clicked.connect(self._submit_form)
        layout.addWidget(self._submit)

        self._reset = QPushButton(tr_text("비밀번호를 잊으셨나요?"))
        self._reset.setProperty("role", "ghost")
        self._reset.clicked.connect(self._request_password_reset)
        layout.addWidget(self._reset)

        self._toggle_mode = QPushButton()
        self._toggle_mode.setProperty("role", "secondary")
        self._toggle_mode.clicked.connect(self._toggle_auth_mode)
        layout.addWidget(self._toggle_mode)

        divider = QLabel(tr_text("또는"))
        divider.setProperty("tone", "muted")
        divider.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(divider)

        self._guest = QPushButton(tr_text("게스트로 계속"))
        self._guest.setObjectName("guestContinue")
        self._guest.clicked.connect(self.guest_requested)
        layout.addWidget(self._guest)

        self._legal_notice = QLabel(
            tr_text(
                "본 서비스는 만 14세 이상만 이용 가능하며, 회원가입 시 서비스 이용약관 및 개인정보 처리방침에 동의해야 합니다."
            )
        )
        self._legal_notice.setProperty("tone", "muted")
        self._legal_notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._legal_notice.setWordWrap(True)
        self._legal_notice.hide()
        layout.addWidget(self._legal_notice)

        legal_layout = QHBoxLayout()
        legal_layout.setSpacing(METRICS.space_2)
        legal_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._privacy_btn = QPushButton(tr_text("개인정보 처리방침"))
        self._privacy_btn.setProperty("role", "ghost")
        self._privacy_btn.setObjectName("authPrivacyLink")
        self._privacy_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(PRIVACY_POLICY_URL))
        )
        legal_layout.addWidget(self._privacy_btn)

        legal_sep = QLabel("·")
        legal_sep.setProperty("tone", "muted")
        legal_layout.addWidget(legal_sep)

        self._terms_btn = QPushButton(tr_text("이용약관"))
        self._terms_btn.setProperty("role", "ghost")
        self._terms_btn.setObjectName("authTermsLink")
        self._terms_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(TERMS_OF_SERVICE_URL))
        )
        legal_layout.addWidget(self._terms_btn)

        layout.addLayout(legal_layout)
        layout.addStretch(1)

        allow_tab_focus(page)
        self._email.returnPressed.connect(self._submit_form)
        self._password.returnPressed.connect(self._submit_form)
        self._password_confirm.returnPressed.connect(self._submit_form)
        QWidget.setTabOrder(self._email, self._password)
        QWidget.setTabOrder(self._password, self._password_confirm)
        QWidget.setTabOrder(self._password_confirm, self._show_password)
        QWidget.setTabOrder(self._show_password, self._age_consent)
        QWidget.setTabOrder(self._age_consent, self._terms_consent)
        QWidget.setTabOrder(self._terms_consent, self._privacy_consent)
        QWidget.setTabOrder(self._privacy_consent, self._submit)
        QWidget.setTabOrder(self._submit, self._reset)
        QWidget.setTabOrder(self._reset, self._toggle_mode)
        QWidget.setTabOrder(self._toggle_mode, self._guest)
        QWidget.setTabOrder(self._guest, self._privacy_btn)
        QWidget.setTabOrder(self._privacy_btn, self._terms_btn)
        return page

    def _build_verification_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(METRICS.space_3)
        layout.addStretch(1)

        title = QLabel(tr_text("이메일을 확인해 주세요"))
        title.setProperty("role", "title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        self._verification_text = QLabel()
        self._verification_text.setWordWrap(True)
        self._verification_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._verification_text)

        self._verification_status = QLabel()
        self._verification_status.setWordWrap(True)
        self._verification_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._verification_status)

        self._verification_resend = QPushButton(tr_text("인증 메일 다시 보내기"))
        self._verification_resend.setObjectName("resendVerification")
        self._verification_resend.clicked.connect(
            lambda: self.resend_requested.emit(self._verification_email)
        )
        layout.addWidget(self._verification_resend)

        back = QPushButton(tr_text("로그인으로 돌아가기"))
        back.setProperty("role", "primary")
        back.clicked.connect(self._leave_verification)
        layout.addWidget(back)
        layout.addStretch(1)
        return page

    def _leave_verification(self) -> None:
        # A late resend response belongs to this page, not to the next login.
        self.flow_cancelled.emit()
        self.show_login()

    @staticmethod
    def _error_label() -> QLabel:
        label = QLabel()
        label.setProperty("tone", "danger")
        label.setWordWrap(True)
        label.hide()
        return label

    def show_login(self, message: str = "") -> None:
        self._mode = AuthMode.LOGIN
        self._stack.setCurrentWidget(self._form_scroll)
        self._title.setText(tr_text("로그인"))
        self._submit.setText(tr_text("로그인"))
        self._toggle_mode.setText(tr_text("새 계정 만들기"))
        self._reset.show()
        self._set_confirmation_visible(False)
        self._legal_notice.hide()
        self.clear_errors()
        self.set_status(self._form_status(message))
        self._form_scroll.verticalScrollBar().setValue(0)
        self._email.setFocus(Qt.FocusReason.OtherFocusReason)

    def show_signup(self) -> None:
        self._mode = AuthMode.SIGNUP
        self._stack.setCurrentWidget(self._form_scroll)
        self._title.setText(tr_text("회원가입"))
        self._submit.setText(tr_text("계정 만들기"))
        self._toggle_mode.setText(tr_text("이미 계정이 있습니다"))
        self._reset.hide()
        self._age_consent.setChecked(False)
        self._terms_consent.setChecked(False)
        self._privacy_consent.setChecked(False)
        self._set_confirmation_visible(True)
        self._legal_notice.show()
        self.clear_errors()
        self.set_status(self._form_status())
        self._form_scroll.verticalScrollBar().setValue(0)
        self._email.setFocus(Qt.FocusReason.OtherFocusReason)

    def show_verification(self, email: str) -> None:
        if self._verification_page is None:
            self._verification_page = self._build_verification_page()
            self._stack.addWidget(self._verification_page)
        self.set_verification_busy(False)
        self._verification_email = email
        self._verification_text.setText(
            tr_text(
                "{email} 주소로 보낸 인증 링크를 연 뒤 로그인해 주세요.",
                email=email,
            )
        )
        self._verification_status.clear()
        self._stack.setCurrentWidget(self._verification_page)

    def set_verification_busy(self, busy: bool) -> None:
        self._verification_resend.setEnabled(not busy)
        if busy:
            self.set_verification_status(tr_text("인증 메일을 보내고 있습니다."))

    def set_verification_status(self, message: str, *, error: bool = False) -> None:
        self._verification_status.setText(tr_text(message))
        set_style_property(
            self._verification_status, "tone", "danger" if error else "success"
        )

    def _form_status(self, message: str = "") -> str:
        return (
            tr_text("온라인 기능을 확인하고 있습니다…")
            if self._online_pending
            else message
        )

    def set_online_available(self, available: bool) -> None:
        self._online_pending = False
        for widget in (
            self._email,
            self._password,
            self._password_confirm,
            self._age_consent,
            self._terms_consent,
            self._privacy_consent,
            self._submit,
        ):
            widget.setEnabled(available)
        self._reset.setEnabled(available)
        self._toggle_mode.setEnabled(available)
        if not available:
            self.set_status(
                tr_text(
                    "온라인 계정 설정이 없습니다. 게스트로는 계속 사용할 수 있습니다."
                ),
                error=True,
            )

    def set_online_pending(self) -> None:
        """Allow typing and local guest access, but no request until policy approval."""
        self._online_pending = True
        self._submit.setEnabled(False)
        self._reset.setEnabled(False)
        self.set_status(self._form_status())

    def set_busy(self, busy: bool) -> None:
        self._online_pending = False
        for widget in (
            self._email,
            self._password,
            self._password_confirm,
            self._show_password,
            self._age_consent,
            self._terms_consent,
            self._privacy_consent,
            self._submit,
            self._reset,
            self._toggle_mode,
            self._guest,
        ):
            widget.setEnabled(not busy)
        if busy:
            self.set_status(tr_text("요청을 처리하고 있습니다…"))

    def set_status(self, message: str, *, error: bool = False) -> None:
        self._status.setText(tr_text(message))
        set_style_property(self._status, "tone", "danger" if error else "muted")

    def clear_errors(self) -> None:
        for field, label in (
            (self._email, self._email_error),
            (self._password, self._password_error),
            (self._password_confirm, self._confirm_error),
        ):
            label.clear()
            label.hide()
            set_style_property(field, "invalid", False)
        self._consent_error.clear()
        self._consent_error.hide()

    def show_auth_error(self, message: str, *, field: str | None = None) -> None:
        if field == "email":
            self._show_field_error(self._email, self._email_error, tr_text(message))
        elif field == "password":
            self._show_field_error(
                self._password, self._password_error, tr_text(message)
            )
        else:
            self.set_status(message, error=True)

    def _show_field_error(self, field: QLineEdit, label: QLabel, message: str) -> None:
        label.setText(message)
        label.show()
        set_style_property(field, "invalid", True)
        field.setFocus(Qt.FocusReason.OtherFocusReason)

    def _toggle_auth_mode(self) -> None:
        if self._mode is AuthMode.LOGIN:
            self.show_signup()
        else:
            self.show_login()

    def _set_confirmation_visible(self, visible: bool) -> None:
        self._confirm_label.setVisible(visible)
        self._password_confirm.setVisible(visible)
        self._confirm_error.setVisible(visible and bool(self._confirm_error.text()))
        self._signup_consents_widget.setVisible(visible)
        self._consent_error.setVisible(visible and bool(self._consent_error.text()))

    def _set_password_visible(self, visible: bool) -> None:
        mode = QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        self._password.setEchoMode(mode)
        self._password_confirm.setEchoMode(mode)

    def _validate(self) -> bool:
        self.clear_errors()
        email = self._email.text().strip()
        password = self._password.text()
        valid = True
        if "@" not in email or email.startswith("@") or email.endswith("@"):
            self._show_field_error(
                self._email,
                self._email_error,
                tr_text("올바른 이메일 주소를 입력해 주세요."),
            )
            valid = False
        if len(password) < 6:
            self._show_field_error(
                self._password,
                self._password_error,
                tr_text("비밀번호는 6자 이상 입력해 주세요."),
            )
            valid = False
        if self._mode is AuthMode.SIGNUP and password != self._password_confirm.text():
            self._show_field_error(
                self._password_confirm,
                self._confirm_error,
                tr_text("비밀번호가 서로 다릅니다."),
            )
            valid = False
        if self._mode is AuthMode.SIGNUP and not (
            self._age_consent.isChecked()
            and self._terms_consent.isChecked()
            and self._privacy_consent.isChecked()
        ):
            self._consent_error.setText(
                tr_text("필수 약관 및 만 14세 이상 확인에 모두 동의해 주세요.")
            )
            self._consent_error.show()
            valid = False
        return valid

    def _submit_form(self) -> None:
        if not self._submit.isEnabled() or not self._validate():
            return
        email = self._email.text().strip()
        password = self._password.text()
        if self._mode is AuthMode.LOGIN:
            self.sign_in_requested.emit(email, password)
        else:
            self.sign_up_requested.emit(email, password)

    def _request_password_reset(self) -> None:
        self.clear_errors()
        email = self._email.text().strip()
        if "@" not in email or email.startswith("@") or email.endswith("@"):
            self._show_field_error(
                self._email,
                self._email_error,
                tr_text("재설정 메일을 받을 이메일 주소를 입력해 주세요."),
            )
            return
        self.password_reset_requested.emit(email)


class GuestNoticeDialog(QDialog):
    """첫 프로필 진입 전에 한 번 표시하는 필수 듀얼 데이터 고지."""

    CONTENT_WIDTH = 452

    def __init__(
        self, parent: QWidget | None = None, *, registered: bool = False
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr_text("듀얼 데이터 사용 안내"))
        self.setModal(True)
        self.setMinimumWidth(scaled(self.CONTENT_WIDTH) + 2 * METRICS.space_6)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            METRICS.space_6, METRICS.space_6, METRICS.space_6, METRICS.space_6
        )
        layout.setSpacing(METRICS.space_4)
        # 고지 본문은 어느 한 줄도 잘려서는 안 되므로 레이아웃이 요구하는 높이를 보장한다.
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)

        layout.addWidget(
            _wrapped_label(
                tr_text("계정으로 계속하기 전에 확인해 주세요")
                if registered
                else tr_text("게스트로 계속하기 전에 확인해 주세요"),
                scaled(self.CONTENT_WIDTH),
                role="title",
            )
        )

        if registered:
            body_text = tr_text(
                "계정 기록은 이 PC에 먼저 저장되고 서버의 개인 기록과 동기화됩니다.\n\n"
                "1. 계정 개인 기록 동기화: 승패, 선·후공, 덱 분류, 턴 수, 종료 방식, "
                "플레이 문맥과 점수, 기록 시각·시간대, 경기 식별자, 자유 입력 메모(note)를 "
                "동기화합니다. 장치 식별자(installation_id), 표시 이름(로그인 이메일), "
                "앱·payload 버전도 전송합니다.\n\n"
                "2. 듀얼 환경 분석: 서버는 개인 기록에서 허용된 경기 정보만 추출하여 "
                "별도 관측으로 보관합니다. 분석 관측에는 메모·이메일·표시 이름·비밀번호·"
                "인증 토큰·로컬 경로·OS 사용자명을 포함하지 않습니다. 가명 기여자 키와 "
                "경기 식별자를 사용하며 완전한 익명 데이터는 아닙니다.\n\n"
                "수정이 서버에 반영되면 분석 관측도 갱신됩니다. 경기 삭제는 개인 기록의 "
                "삭제 표시와 분석 관측의 철회 표시로 처리하며, 분석 관측 자체는 보존합니다. "
                "계정 삭제는 개인 데이터를 삭제하지만 분석 관측을 삭제하거나 철회하지 "
                "않습니다. 앱 초기화는 서버 데이터 삭제가 아닙니다.\n\n"
                "오프라인에서도 기록할 수 있으며, 연결이 복구되면 전송이 재개됩니다."
            )
        else:
            body_text = tr_text(
                "게스트 기록은 이 PC에 계속 보관됩니다. 네트워크에 연결되면 "
                "듀얼 환경 분석을 위해 아래 게임 정보가 자동으로 전송됩니다.\n\n"
                "전송: 승패, 선·후공, 덱 분류, 턴 수, 종료 방식, 플레이 문맥과 점수, "
                "기록 시각·시간대 오프셋(timezone_offset_minutes), 장치 식별자"
                "(installation_id), 경기 고유 식별자(sync_id), 앱·payload 버전\n\n"
                "전송하지 않음: 자유 입력 메모, 이메일, 표시 이름, 로그인 비밀번호·인증 토큰, "
                "로컬 파일 경로와 OS 사용자명\n\n"
                "서버는 가명 기여자 키와 경기 식별자로 분석 관측을 보관합니다. "
                "완전한 익명 데이터는 아닙니다. 수정·삭제 요청이 서버에 반영되면 "
                "관측이 갱신되거나 철회 표시됩니다. 철회 후에도 분석 관측 자체는 보존합니다. "
                "앱 초기화는 서버 관측 철회가 아닙니다.\n\n"
                "오프라인에서도 기록할 수 있으며, 연결이 복구되면 전송이 재개됩니다."
            )
        body = _wrapped_label(
            body_text,
            scaled(self.CONTENT_WIDTH),
        )
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(body, 1)

        layout.addWidget(
            _wrapped_label(
                tr_text("이 데이터 전송은 서비스 제공의 필수 조건입니다."),
                scaled(self.CONTENT_WIDTH),
                tone="muted",
            )
        )

        privacy_link = QPushButton(tr_text("개인정보 처리방침 전문 보기"))
        privacy_link.setProperty("role", "ghost")
        privacy_link.setObjectName("guestNoticePrivacyLink")
        privacy_link.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(PRIVACY_POLICY_URL))
        )
        layout.addWidget(privacy_link)

        buttons = QHBoxLayout()
        buttons.setSpacing(METRICS.space_2)
        cancel = QPushButton(tr_text("돌아가기"))
        cancel.clicked.connect(self.reject)
        accept = QPushButton(
            tr_text("확인하고 계정으로 계속")
            if registered
            else tr_text("확인하고 게스트로 계속")
        )
        accept.setObjectName("acceptGuestConsent")
        accept.setProperty("role", "primary")
        accept.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(accept)
        layout.addLayout(buttons)
        accept.setFocus()


class GuestRecordChoiceDialog(QDialog):
    """게스트에서 등록 계정으로 전환하기 전 원본 기록 처리를 확인한다."""

    CONTENT_WIDTH = 424

    def __init__(self, record_count: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.choice = GuestRecordChoice.LATER
        self.setWindowTitle(tr_text("게스트 기록 처리"))
        self.setModal(True)
        self.setMinimumWidth(scaled(self.CONTENT_WIDTH) + 2 * METRICS.space_6)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            METRICS.space_6, METRICS.space_6, METRICS.space_6, METRICS.space_6
        )
        layout.setSpacing(METRICS.space_6)
        # 줄바꿈된 설명이 잘려 보이지 않도록 레이아웃이 요구하는 높이를 보장한다.
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)

        header = QVBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(METRICS.space_2)
        header.addWidget(
            _wrapped_label(
                tr_text(
                    "게스트 기록 {record_count}건이 있습니다.",
                    record_count=record_count,
                ),
                scaled(self.CONTENT_WIDTH),
                role="title",
            )
        )
        header.addWidget(
            _wrapped_label(
                tr_text(
                    "이 기록을 현재 계정으로 가져올지 선택해 주세요. "
                    "원본 게스트 기록은 어떤 경우에도 삭제되지 않습니다."
                ),
                scaled(self.CONTENT_WIDTH),
            )
        )
        layout.addLayout(header)

        import_button = self._add_choice(
            layout,
            text=tr_text("현재 계정으로 가져오기"),
            caption=tr_text("기록을 계정으로 복사한 뒤 계정으로 전환합니다."),
            choice=GuestRecordChoice.IMPORT,
            primary=True,
        )
        keep = self._add_choice(
            layout,
            text=tr_text("게스트에 보관하고 계정으로 전환"),
            caption=tr_text(
                "가져오지 않고 계정으로 전환합니다. 기록은 게스트에 남아 있습니다."
            ),
            choice=GuestRecordChoice.KEEP,
        )
        later = self._add_choice(
            layout,
            text=tr_text("나중에 결정"),
            caption=tr_text("전환을 취소하고 게스트로 계속 사용합니다."),
            choice=GuestRecordChoice.LATER,
        )

        QWidget.setTabOrder(import_button, keep)
        QWidget.setTabOrder(keep, later)
        import_button.setFocus(Qt.FocusReason.OtherFocusReason)

    def _add_choice(
        self,
        layout: QVBoxLayout,
        *,
        text: str,
        caption: str,
        choice: GuestRecordChoice,
        primary: bool = False,
    ) -> QPushButton:
        button = QPushButton(text)
        if primary:
            button.setProperty("role", "primary")
        button.setAccessibleDescription(caption)
        button.clicked.connect(lambda: self._finish(choice))

        group = QVBoxLayout()
        group.setContentsMargins(0, 0, 0, 0)
        group.setSpacing(METRICS.space_1)
        group.addWidget(button)
        group.addWidget(
            _wrapped_label(caption, scaled(self.CONTENT_WIDTH), tone="muted")
        )
        layout.addLayout(group)
        return button

    def _finish(self, choice: GuestRecordChoice) -> None:
        self.choice = choice
        self.accept()


class ConflictDialog(QDialog):
    """양쪽 값을 나란히 비교하고 충돌 해결 payload를 선택한다."""

    resolution_requested = Signal()

    _FIELD_LABELS = {
        "played_at": "플레이 시각",
        "result": "결과",
        "turn_order": "선후공",
        "my_deck": "내 덱",
        "opp_deck": "상대 덱",
        "turns": "턴 수",
        "end_reason": "종료 방식",
        "note": "개인 메모",
        "play_context_id": "경기 문맥",
        "standing_kind": "상태 종류",
        "rank_tier_before": "이전 티어",
        "rank_tier_after": "이후 티어",
        "rank_division_before": "이전 단계",
        "rank_division_after": "이후 단계",
        "rating_before": "이전 레이팅",
        "rating_after": "이후 레이팅",
        "event_points_before": "이전 점수",
        "event_points_after": "이후 점수",
        "timezone_offset_minutes": "시간대 오프셋(분)",
        "environment_version_id": "환경 버전",
        "deleted_at": "삭제 상태",
    }

    def __init__(self, conflict: SyncConflict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._themes = frozenset(active_themes())
        self.setWindowTitle(tr_text("동기화 충돌 해결"))
        self.setModal(True)
        self.resize(scaled(760), scaled(520))
        self.setMinimumSize(scaled(620), scaled(420))
        self.resolution: str | None = None
        self.merged_payload: dict | None = None
        self._submitted_payload: dict | None = None
        self._conflict = conflict
        self._choices: dict[str, QComboBox] = {}
        self._draft_values: dict[str, object] = {}
        self._busy = False
        self._available = True
        self._requires_confirmation = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            METRICS.space_6, METRICS.space_6, METRICS.space_6, METRICS.space_6
        )
        layout.setSpacing(METRICS.space_3)
        title = QLabel(tr_text("다른 장치와 이 장치에서 같은 기록을 변경했습니다."))
        title.setProperty("role", "title")
        title.setWordWrap(True)
        layout.addWidget(title)
        help_text = QLabel(
            tr_text(
                "어느 값도 자동으로 버리지 않습니다. 전체 버전을 선택하거나, "
                "필드별 선택 내용을 확인한 뒤 적용하세요."
            )
        )
        help_text.setProperty("tone", "muted")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        self._remote_notice = QLabel()
        self._remote_notice.setWordWrap(True)
        self._remote_notice.setProperty("tone", "danger")
        layout.addWidget(self._remote_notice)

        table = self._table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(
            [
                tr_text("필드"),
                tr_text("이 장치"),
                tr_text("서버"),
                tr_text("적용할 값"),
            ]
        )
        table.setAccessibleName(tr_text("충돌 필드 비교"))
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        self._populate_comparison()
        layout.addWidget(table, 1)

        self._confirmation = QCheckBox(
            tr_text("최신 비교와 적용할 선택 내용을 확인했습니다")
        )
        self._confirmation.toggled.connect(self._update_actions)
        self._confirmation.hide()
        layout.addWidget(self._confirmation)

        self._status = QLabel()
        self._status.setObjectName("conflictResolutionStatus")
        self._status.setWordWrap(True)
        self._status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self._status)

        buttons = QHBoxLayout()
        remote = QPushButton(tr_text("서버 버전 사용"))
        remote.clicked.connect(lambda: self._finish("remote"))
        buttons.addWidget(remote)
        local = QPushButton(tr_text("이 장치 버전 사용"))
        local.clicked.connect(lambda: self._finish("local"))
        buttons.addWidget(local)
        merged = QPushButton(tr_text("선택 내용 적용"))
        merged.setProperty("role", "primary")
        merged.clicked.connect(lambda: self._finish("merged"))
        buttons.addWidget(merged)
        self._apply_buttons = (remote, local, merged)
        for button in self._apply_buttons:
            button.setAutoDefault(False)
        layout.addLayout(buttons)

        self._cancel = QPushButton(tr_text("나중에 해결"))
        self._cancel.setAutoDefault(False)
        self._cancel.clicked.connect(self.reject)
        layout.addWidget(self._cancel)
        allow_tab_focus(self)

    @property
    def conflict(self) -> SyncConflict:
        return self._conflict

    def _populate_comparison(
        self, draft: dict | None = None, sources: dict[str, str] | None = None
    ) -> None:
        conflict = self._conflict
        self._remote_notice.setText(
            tr_text(
                "서버에 이 기록이 없습니다. 서버 버전을 사용하면 이 장치의 기록도 삭제됩니다."
            )
            if conflict.remote_payload.get("missing")
            else ""
        )
        self._remote_notice.setVisible(bool(conflict.remote_payload.get("missing")))
        fields = [*PRIVATE_GAME_FIELDS, "deleted_at"]
        differing = [
            field
            for field in fields
            if conflict.local_payload.get(field) != conflict.remote_payload.get(field)
            or (
                draft is not None
                and draft.get(field) != conflict.local_payload.get(field)
            )
        ]
        self._choices.clear()
        self._draft_values.clear()
        self._table.clearContents()
        self._table.setRowCount(len(differing))
        for row, field in enumerate(differing):
            local = conflict.local_payload.get(field)
            remote = conflict.remote_payload.get(field)
            field_label = tr_text(self._FIELD_LABELS.get(field, field))
            for column, text in enumerate(
                (
                    field_label,
                    self._display_value(field, local),
                    self._display_value(field, remote),
                )
            ):
                item = QTableWidgetItem(text)
                item.setToolTip(self._tooltip(text))
                self._table.setItem(row, column, item)
            choice = QComboBox()
            choice.setMinimumContentsLength(10)
            choice.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            choice.addItem(tr_text("이 장치"), "local")
            choice.addItem(tr_text("서버"), "remote")
            choice.setAccessibleName(tr_text("{field}에 적용할 값", field=field_label))
            if draft is not None:
                value = draft.get(field)
                source = (sources or {}).get(field, "remote")
                if source == "remote" and value == remote:
                    choice.setCurrentIndex(1)
                elif value == local:
                    choice.setCurrentIndex(0)
                elif value == remote:
                    choice.setCurrentIndex(1)
                else:
                    display_value = self._display_value(field, value)
                    prev_text = tr_text("이전 선택: {value}", value=display_value)
                    choice.addItem(prev_text, "draft")
                    choice.setItemData(
                        2, self._tooltip(display_value), Qt.ItemDataRole.ToolTipRole
                    )
                    choice.setCurrentIndex(2)
                    choice.setAccessibleDescription(prev_text)
                    self._draft_values[field] = value
            self._table.setCellWidget(row, 3, choice)
            self._choices[field] = choice
        allow_tab_focus(self._table)

    def _selected_payload(self) -> dict:
        payload = dict(self._conflict.remote_payload)
        for field, choice in self._choices.items():
            if choice.currentData() == "local":
                payload[field] = self._conflict.local_payload.get(field)
            elif choice.currentData() == "draft":
                payload[field] = self._draft_values[field]
        return payload

    def reload_conflict(self, conflict: SyncConflict) -> None:
        """초안 값을 남기고 최신 비교를 다시 확인해야만 적용할 수 있게 한다."""
        draft = (
            self._submitted_payload
            if self._submitted_payload is not None
            else self._selected_payload()
        )
        sources = {
            field: choice.currentData() for field, choice in self._choices.items()
        }
        self._conflict = conflict
        self._populate_comparison(draft, sources)
        self._requires_confirmation = True
        self._confirmation.setChecked(False)
        self._confirmation.show()
        self._cancel.setText(tr_text("초안 버리고 닫기"))
        self.set_busy(False)
        self._status.setText(
            tr_text(
                "저장된 충돌은 정리되었지만 이전 선택은 보존했습니다. 초안을 버리고 닫거나, 최신 비교를 확인한 뒤 다시 적용해 주세요."
            )
            if conflict.resolved
            else tr_text(
                "서버 또는 이 장치의 기록이 변경되었습니다. 이전 선택은 보존했습니다. 초안을 버리고 닫거나, 최신 비교를 확인한 뒤 다시 적용해 주세요."
            )
        )
        set_style_property(self._status, "tone", "danger")
        self._confirmation.setFocus(Qt.FocusReason.OtherFocusReason)

    def _update_actions(self) -> None:
        enabled = not self._busy and self._available
        confirmed = not self._requires_confirmation or self._confirmation.isChecked()
        for button in self._apply_buttons:
            button.setEnabled(enabled and confirmed)
        for choice in self._choices.values():
            choice.setEnabled(enabled)
        self._confirmation.setEnabled(enabled)
        self._cancel.setEnabled(not self._busy)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_actions()
        if busy:
            self._status.setText(
                tr_text(
                    "최신 서버 기록을 확인하고 적용하고 있습니다. "
                    "처리가 끝날 때까지 이 창을 닫을 수 없습니다."
                )
            )
            set_style_property(self._status, "tone", "muted")

    def show_error(self, message: str) -> None:
        self.set_busy(False)
        self._status.setText(
            tr_text("{message}\n선택 내용은 유지됩니다.", message=tr_text(message))
        )
        set_style_property(self._status, "tone", "danger")

    def show_unavailable(self, message: str) -> None:
        self._available = False
        self.show_error(message)
        self._cancel.setText(tr_text("닫기"))

    def reject(self) -> None:
        if not self._busy:
            super().reject()

    def done(self, result: int) -> None:
        if not self._busy:
            super().done(result)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._busy:
            event.ignore()
        else:
            super().closeEvent(event)

    def _display_value(self, field: str, value: object) -> str:
        if value is None:
            return tr_text("없음")
        if not isinstance(value, str):
            return str(value)
        if not value:
            return tr_text("빈 값")
        match field:
            case "result":
                return result_label(value)
            case "turn_order":
                return turn_order_label(value)
            case "end_reason":
                return end_reason_label(value)
            case "my_deck" | "opp_deck":
                return deck_display_name(value, themes=self._themes)
            case "standing_kind":
                return standing_kind_label(value)
            case "rank_tier_before" | "rank_tier_after":
                return rank_tier_label(value)
        return value

    @staticmethod
    def _tooltip(text: str) -> str:
        # Qt가 사용자 메모에 들어 있는 태그를 서식으로 해석하지 않게 한다.
        return f"<pre>{escape(text)}</pre>" if "<" in text else text

    def _finish(self, resolution: str) -> None:
        if self._busy or not self._available:
            return
        if self._requires_confirmation and not self._confirmation.isChecked():
            return
        self.resolution = resolution
        self._submitted_payload = dict(
            self._selected_payload()
            if resolution == "merged"
            else self._conflict.local_payload
            if resolution == "local"
            else self._conflict.remote_payload
        )
        self.merged_payload = (
            self._submitted_payload if resolution == "merged" else None
        )
        self.set_busy(True)
        self.resolution_requested.emit()


class AccountDialog(QDialog):
    """현재 프로필 상태와 로그인·로그아웃·계정 운영 동작을 제공한다."""

    login_requested = Signal()
    logout_requested = Signal()
    sync_requested = Signal()
    conflicts_requested = Signal()
    export_requested = Signal()
    sign_out_all_requested = Signal()
    delete_account_requested = Signal()

    def __init__(
        self,
        profile_name: str,
        status_text: str,
        *,
        registered: bool,
        conflict_count: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr_text("계정 및 동기화"))
        self.setModal(True)
        self.setMinimumWidth(scaled(360))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            METRICS.space_6, METRICS.space_6, METRICS.space_6, METRICS.space_6
        )
        layout.setSpacing(METRICS.space_3)
        title = QLabel(tr_text(profile_name))
        title.setProperty("role", "title")
        layout.addWidget(title)

        status = QLabel(status_text)
        status.setWordWrap(True)
        layout.addWidget(status)

        sync_note = QLabel(
            tr_text(
                "게임 기록은 항상 현재 프로필의 로컬 DB에 먼저 저장되며, "
                "네트워크가 가능할 때 백그라운드에서 자동 업로드됩니다."
            )
        )
        sync_note.setProperty("tone", "muted")
        sync_note.setWordWrap(True)
        layout.addWidget(sync_note)

        sync_now = QPushButton(tr_text("지금 동기화"))
        sync_now.setAccessibleName(tr_text("실패한 항목을 포함해 지금 동기화"))
        sync_now.clicked.connect(self.sync_requested)
        layout.addWidget(sync_now)

        if registered and conflict_count:
            conflicts = QPushButton(
                tr_text("동기화 충돌 {count}건 해결", count=conflict_count)
            )
            conflicts.setAccessibleName(
                tr_text(
                    "보존된 동기화 충돌 {count}건 확인 및 해결", count=conflict_count
                )
            )
            conflicts.clicked.connect(self.conflicts_requested)
            layout.addWidget(conflicts)

        login = QPushButton(
            tr_text("다른 계정으로 전환")
            if registered
            else tr_text("로그인 또는 회원가입")
        )
        login.setProperty("role", "primary")
        login.clicked.connect(self.login_requested)
        layout.addWidget(login)

        if registered:
            logout = QPushButton(tr_text("로그아웃"))
            logout.clicked.connect(self.logout_requested)
            layout.addWidget(logout)

        if registered:
            layout.addSpacing(METRICS.space_2)
            sign_out_all = QPushButton(tr_text("모든 기기에서 로그아웃"))
            sign_out_all.setProperty("role", "danger")
            sign_out_all.clicked.connect(self.sign_out_all_requested)
            layout.addWidget(sign_out_all)

            export_data = QPushButton(tr_text("내 데이터 내보내기"))
            export_data.clicked.connect(self.export_requested)
            layout.addWidget(export_data)

            delete_account = QPushButton(tr_text("계정 삭제"))
            delete_account.setProperty("role", "danger")
            delete_account.clicked.connect(self.delete_account_requested)
            layout.addWidget(delete_account)

        close = QPushButton(tr_text("닫기"))
        close.clicked.connect(self.reject)
        layout.addWidget(close)

        preferred_width = scaled(420)
        self.setMinimumHeight(layout.heightForWidth(self.minimumWidth()))
        self.resize(preferred_width, layout.heightForWidth(preferred_width))
