"""Load the plotting libraries once without blocking the Qt event loop."""

from __future__ import annotations

import logging
from threading import Thread

from PySide6.QtCore import QObject, Qt, Signal, Slot


class ChartLoader(QObject):
    finished = Signal()
    _imported = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.ready = False
        self.loading = False
        self._imported.connect(self._finish, Qt.ConnectionType.QueuedConnection)

    def prepare(self) -> None:
        if self.ready or self.loading:
            return
        self.loading = True
        # Import only. All plots and scene items are constructed on the GUI thread.
        Thread(target=self._load, name="mdlogger-charts").start()

    def _load(self) -> None:
        try:
            import pyqtgraph  # noqa: F401
        except Exception:
            logging.exception("Could not load pyqtgraph")
            self._imported.emit(False)
        else:
            self._imported.emit(True)

    @Slot(bool)
    def _finish(self, ready: bool) -> None:
        self.loading = False
        self.ready = ready
        self.finished.emit()
