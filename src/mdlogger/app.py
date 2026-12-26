"""앱 진입점: QApplication 구성, DB 초기화, 메인 창 표시."""

from __future__ import annotations

import sys
from threading import Thread

from PySide6.QtCore import QLockFile, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from . import sync as deck_sync
from ._version import __version__
from .app_controller import AppController
from .app_settings import SettingsRepository, UiLanguage, effective_reduce_motion
from .auth.credential_store import KeyringCredentialStore
from .auth.session_manager import SessionManager
from .decks import load_decks
from .environment import (
    EnvironmentVersionClient,
    reset_current_environment,
    set_current_environment,
)
from .game_service import GameService
from .i18n import install_translators, tr_text
from .paths import DATA_DIR
from .profile_router import CONSENT_VERSION, ProfileRouter
from .profiles import ProfileManager
from .release_policy import ReleasePolicy, ReleasePolicyClient, apply_startup_policy
from .remote.config import RemoteConfig, get_remote_config
from .remote.settings_sync import SettingsSyncClient
from .ui.focus import install_pointer_focus_only
from .ui.icons import application_icon
from .ui.main_window import MainWindow
from .ui.result_view import set_result_motion_enabled
from .ui.theme import apply_theme
from .update_controller import UpdateController
from .updater import (
    UpdateError,
    acknowledge_update_startup,
    acquire_application_mutex,
    authorize_update,
    cancel_update,
    check_update,
    download_update,
    launch_update,
)


class _StartupChecks(QObject):
    """Keep network waits off the GUI thread and publish results in startup order."""

    resolved = Signal(bool)
    _policy_ready = Signal(object)
    _environment_ready = Signal(object)

    def __init__(self, config: RemoteConfig) -> None:
        super().__init__()
        self._config = config
        self._reset = False
        self._closed = False
        self._policy_ready.connect(
            self._apply_policy, Qt.ConnectionType.QueuedConnection
        )
        self._environment_ready.connect(
            self._apply_environment, Qt.ConnectionType.QueuedConnection
        )

    def start(self) -> None:
        Thread(target=self._fetch_policy, name="mdlogger-policy", daemon=True).start()

    def _fetch_policy(self) -> None:
        try:
            policy = ReleasePolicyClient(self._config).fetch()
        except Exception:
            policy = None  # Even an unexpected transport error must honor the cache.
        self._policy_ready.emit(policy)

    @Slot(object)
    def _apply_policy(self, policy: ReleasePolicy | None) -> None:
        if self._closed:
            return
        _, allowed = apply_startup_policy(
            policy, DATA_DIR / "release_policy_cache.json", persist=not self._reset
        )
        if allowed and not self._reset:
            Thread(
                target=self._fetch_environment, name="mdlogger-environment", daemon=True
            ).start()
        self.resolved.emit(allowed)

    def _fetch_environment(self) -> None:
        try:
            env_id = EnvironmentVersionClient(self._config).fetch_current()
        except Exception:
            env_id = None
        self._environment_ready.emit(env_id)

    @Slot(object)
    def _apply_environment(self, env_id: str | None) -> None:
        if not self._closed and not self._reset:
            set_current_environment(env_id)

    @Slot()
    def invalidate(self) -> None:
        self._reset = True

    def close(self) -> None:
        self._closed = True


def _show_startup_problem(app: QApplication, title: str, message: str) -> None:
    # 잠금을 얻지 못한 경우에도 설정은 읽기만 하고 데이터 복구는 시작하지 않는다.
    try:
        language = SettingsRepository().load().ui_language
    except (ValueError, OverflowError, RecursionError):
        language = UiLanguage.KO
    install_translators(app, language)
    QMessageBox.information(None, tr_text(title), tr_text(message))


def main() -> None:
    app = QApplication(sys.argv)
    install_pointer_focus_only(app)
    app.setApplicationName("MDLogger")
    try:
        mutex_acquired = acquire_application_mutex()
    except UpdateError:
        _show_startup_problem(
            app,
            "MDLogger 시작 실패",
            "MDLogger가 이미 실행 중이거나 업데이트 중인지 확인하지 못했습니다. "
            "다른 MDLogger 창을 닫고 업데이트가 끝난 뒤 다시 시도해 주세요.",
        )
        return
    if not mutex_acquired:
        _show_startup_problem(
            app, "MDLogger 실행 중", "이미 실행 중이거나 업데이트가 진행 중입니다."
        )
        return
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        _show_startup_problem(
            app,
            "MDLogger 시작 실패",
            "데이터 폴더를 사용할 수 없습니다. 저장 공간과 폴더 접근 권한을 확인해 주세요.",
        )
        return
    instance_lock = QLockFile(str(DATA_DIR / "mdlogger.lock"))
    instance_lock.setStaleLockTime(0)
    if not instance_lock.tryLock(0):
        if instance_lock.error() == QLockFile.LockError.LockFailedError:
            _show_startup_problem(
                app,
                "MDLogger 실행 중",
                "이 데이터 폴더를 사용하는 앱이 이미 실행 중입니다.",
            )
        else:
            _show_startup_problem(
                app,
                "MDLogger 시작 실패",
                "데이터 폴더를 사용할 수 없습니다. 저장 공간과 폴더 접근 권한을 확인해 주세요.",
            )
        return
    _app_icon = application_icon()
    if _app_icon is not None:
        app.setWindowIcon(_app_icon)  # 모든 창의 타이틀바·태스크바 아이콘

    # 설정을 창 생성 전에 로드해 언어·테마·강조색·UI 크기를 먼저 적용한다(spec §6.4).
    settings_repo = SettingsRepository()
    settings = settings_repo.load()
    settings_warning = settings_repo.load_warning
    install_translators(app, settings.ui_language)
    _theme_controller = apply_theme(
        app,
        mode=settings.theme_mode,
        accent=settings.accent_color,
        ui_scale=settings.ui_scale,
    )
    # 저사양 모드/애니메이션 감소에 따라 승/패 버튼 애니메이션을 시작부터 적용한다.
    set_result_motion_enabled(not effective_reduce_motion(settings))

    profiles = ProfileManager()
    reset_current_environment()
    remote_config = get_remote_config()
    credential_store = KeyringCredentialStore()
    sessions: SessionManager | None = None

    def sync_factory(profile):
        from .game_sync.coordinator import SyncCoordinator
        from .game_sync.engine import SyncEngine
        from .game_sync.modes import GameModesClient
        from .remote.games import RegisteredGamesClient
        from .remote.guest_ingest import GuestIngestClient

        registered_client = (
            RegisteredGamesClient(remote_config) if remote_config is not None else None
        )
        guest_client = (
            GuestIngestClient(remote_config, profile.installation_id)
            if remote_config is not None
            else None
        )

        engine = SyncEngine(
            profile,
            registered_client=registered_client,
            guest_client=guest_client,
            modes_client=(
                GameModesClient(remote_config) if remote_config is not None else None
            ),
            session_manager=sessions,
            can_sync=lambda: (
                remote_config is not None
                and profiles.has_data_consent(CONSENT_VERSION)
                and controller.current_profile is not None
                and controller.current_profile.local_profile_id
                == profile.local_profile_id
            ),
        )
        return SyncCoordinator(engine)

    def _build_window(games: GameService, profile) -> MainWindow:
        window = MainWindow(games, load_decks(), profile, theme=_theme_controller)
        # 메모 설정은 설정 창에서 바뀔 수 있으므로 최신값을 다시 읽는다.
        preferences = settings_repo.load()
        window.set_low_spec_mode(preferences.low_spec_mode)
        window.set_memo_enabled(preferences.memo_enabled)
        window.set_score_input_mode(preferences.score_input_mode)
        return window

    controller = AppController(
        profiles,
        service_factory=lambda profile: GameService.open(profile.database_path),
        window_factory=_build_window,
        sync_factory=sync_factory if remote_config is None else None,
    )
    router = ProfileRouter(
        profiles,
        controller,
        None,
        credential_store=credential_store,
        settings_store=settings_repo,
        theme=_theme_controller,
    )

    def finish_startup(allowed: bool) -> None:
        nonlocal remote_config, sessions
        if not allowed:
            remote_config = None
        settings_client = None
        if remote_config is not None:
            from .auth.supabase_auth import SupabaseAccountService

            sessions = SessionManager(
                SupabaseAccountService(remote_config), credential_store
            )
            settings_client = SettingsSyncClient(remote_config)
        controller.configure_sync(sync_factory)
        router.finish_online_startup(sessions, settings_client)

    checks = _StartupChecks(remote_config) if remote_config is not None else None
    if checks is not None:
        router.data_reset.connect(checks.invalidate)
        checks.resolved.connect(finish_startup)

    def update_parent() -> QWidget:
        window = controller.current_window
        return window if isinstance(window, QWidget) else router.auth_window

    updates = UpdateController(
        __version__,
        parent_window=update_parent,
        ready_to_install=router.ready_for_update,
        begin_handoff=router.begin_update,
        handoff_is_current=router.update_is_current,
        end_handoff=router.end_update,
        pause=controller.pause_for_update,
        resume=controller.resume_after_update,
        data_dir=DATA_DIR,
        check=lambda: check_update(__version__),
        download=download_update,
        launch=launch_update,
        authorize=authorize_update,
        cancel=cancel_update,
        parent=app,
    )
    router.set_update_handler(lambda: updates.check_for_updates(manual=True))
    try:
        router.start(online_pending=checks is not None)
        acknowledge_update_startup(__version__)
        if checks is not None:
            checks.start()
        deck_sync.start_background_sync()
        if settings_warning:
            QTimer.singleShot(
                0,
                lambda: QMessageBox.warning(
                    QApplication.activeWindow(),
                    tr_text("기본 설정으로 복구"),
                    tr_text(settings_warning),
                ),
            )
        QTimer.singleShot(1500, updates.check_for_updates)
        exit_code = app.exec()
    finally:
        if checks is not None:
            checks.close()
        updates.close()
        router.close()
        controller.close()
        instance_lock.unlock()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
