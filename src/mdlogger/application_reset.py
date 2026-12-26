"""MDLogger가 관리하는 로컬 데이터와 저장된 로그인 정보의 초기화 순서."""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum, auto
from typing import TYPE_CHECKING

from . import sync as deck_sync
from .auth.credential_store import CredentialStore, CredentialStoreError
from .environment import reset_current_environment
from .profiles import ProfileError, ProfileManager

if TYPE_CHECKING:
    from .app_controller import AppController
    from .auth.session_manager import SessionManager


class ResetResult(Enum):
    COMPLETED = auto()
    DEFERRED = auto()
    CLOSE_FAILED = auto()
    CREDENTIALS_FAILED = auto()
    RECOVERED = auto()
    RECOVERY_FAILED = auto()


def _clear_credentials(
    active: str | None,
    known: set[str],
    sessions: SessionManager | None,
    credentials: CredentialStore | None,
) -> None:
    """활성 세션은 로그아웃하고 나머지 계정은 이 설치의 토큰만 지운다."""
    inactive = known - {active} if active is not None else known
    if inactive and credentials is None:
        raise CredentialStoreError("Credential store unavailable")
    if active is not None:
        if sessions is not None:
            sessions.sign_out(active)
        elif credentials is not None:
            credentials.delete_refresh_token(active)
        else:
            raise CredentialStoreError("Credential store unavailable")
    if credentials is not None:
        for account in sorted(inactive):
            credentials.delete_refresh_token(account)


def reset_application(
    profiles: ProfileManager,
    controller: AppController,
    sessions: SessionManager | None,
    credentials: CredentialStore | None,
    *,
    cancel_auth: Callable[[], None],
    apply_defaults: Callable[[], None],
) -> ResetResult:
    """동기화가 중단되고 로그인 정보가 정리된 뒤에만 로컬 데이터를 교체한다."""
    profile = controller.current_profile
    active = profile.remote_user_id if profile is not None else None
    try:
        known = set(profiles.credential_account_ids())
        if not controller.close_for_data_reset():
            return ResetResult.DEFERRED
    except Exception:
        return ResetResult.CLOSE_FAILED

    cancel_auth()
    try:
        _clear_credentials(active, known, sessions, credentials)
    except CredentialStoreError:
        return ResetResult.CREDENTIALS_FAILED

    try:
        deck_sync.invalidate_background_sync()
        profiles.reset_local_data()
        reset_current_environment()
        apply_defaults()
    except (OSError, ProfileError):
        try:
            profiles.recover_local_data()
        except (OSError, ProfileError):
            return ResetResult.RECOVERY_FAILED
        return ResetResult.RECOVERED
    return ResetResult.COMPLETED
