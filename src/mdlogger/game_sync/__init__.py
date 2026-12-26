"""로컬 outbox 기반 게임 push 동기화."""

from typing import TYPE_CHECKING

from .models import SyncPhase, SyncStatus

if TYPE_CHECKING:
    from .coordinator import SyncCoordinator
    from .engine import SyncEngine


def __getattr__(name: str):
    # Reading status models should not load the network worker and its clients.
    if name == "SyncCoordinator":
        from .coordinator import SyncCoordinator

        return SyncCoordinator
    if name == "SyncEngine":
        from .engine import SyncEngine

        return SyncEngine
    raise AttributeError(name)


__all__ = ["SyncCoordinator", "SyncEngine", "SyncPhase", "SyncStatus"]
