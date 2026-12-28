"""Entry point for Trỏ chuột phượng hoàng (starts minimized to tray by default)."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

# Ensure project root is on sys.path whether invoked directly or as a module
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import APP_DISPLAY_NAME  # noqa: E402
from app.main_window import MainWindow  # noqa: E402
from app.win_cursor import is_startup_approved  # noqa: E402

SERVER_NAME = "TroPhuongHoang_SingleInstance_v1"


def _send_to_existing(payload: bytes) -> bool:
    """Send a command to an already-running instance. Return True if connected."""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if not sock.waitForConnected(250):
        return False
    sock.write(payload)
    sock.flush()
    sock.waitForBytesWritten(500)
    sock.disconnectFromServer()
    if sock.state() != QLocalSocket.LocalSocketState.UnconnectedState:
        sock.waitForDisconnected(250)
    return True


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_DISPLAY_NAME)
    app.setQuitOnLastWindowClosed(False)

    if "--quit" in sys.argv:
        _send_to_existing(b"QUIT")
        return 0

    autostart = "--autostart" in sys.argv
    allow_sys_cursor = "--no-sys-cursor" not in sys.argv
    if autostart and allow_sys_cursor and not is_startup_approved():
        return 0

    if _send_to_existing(b"PING" if autostart else b"SHOW"):
        return 0

    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.listen(SERVER_NAME)

    start_hidden = "--show" not in sys.argv
    win = MainWindow(
        allow_system_cursor=allow_sys_cursor,
        is_autostart=autostart,
        start_hidden=start_hidden,
    )

    def _on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is None:
            return
        if conn.bytesAvailable() > 0 or conn.waitForReadyRead(500):
            data = bytes(conn.readAll())
            if b"QUIT" in data:
                QTimer.singleShot(0, win.quit_app)
            elif b"SHOW" in data:
                QTimer.singleShot(0, win._restore_window)
        conn.disconnectFromServer()
        conn.deleteLater()

    server.newConnection.connect(_on_new_connection)
    app.aboutToQuit.connect(server.close)

    # Default behavior: start minimized to the bottom-right system tray (^)
    if "--show" in sys.argv:
        win.show()
    else:
        win.hide_to_tray(show_tip=True)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
