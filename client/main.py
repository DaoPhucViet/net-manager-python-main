"""Client process entry point for the Game Cafe System Revamp.

Implements task 15.2 of the spec.

Responsibilities
----------------

1. Resolve the client runtime configuration via
   :func:`client.config.settings.resolve_client_runtime_config` (CLI ->
   environment -> defaults), including the ``rt_host`` / ``rt_port`` of
   the realtime channel and the path to the machine token file.

2. Validate the machine token file using
   :func:`client.config.settings.validate_token_file`.  On failure, print
   a concise diagnostic to ``stderr`` and exit with code ``2`` so the
   surrounding deployment tooling can detect the missing token without
   parsing log files (Req 12.2).

3. Construct the eight collaborators required by the design:
   :class:`ClientState`, :class:`SocketClient`, :class:`LockScreenView`,
   :class:`LoginDialog`, :class:`InSessionPanelView`, and
   :class:`AppController`.

4. Integrate :class:`qasync.QEventLoop` with the Qt event loop so the
   PyQt5 main thread also drives the ``asyncio`` tasks owned by
   ``SocketClient`` (Req 4.2).

5. Schedule ``SocketClient.run`` (which calls ``connect()`` with the
   exponential backoff schedule from task 5.7) and run the loop until
   the QApplication terminates.

This module never mutates :class:`ClientState` directly; every state
change flows through inbound socket signals dispatched by
:class:`AppController`.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import Optional

# Ensure ``BTL_PY`` is importable so that ``import client...`` resolves
# regardless of the working directory the launcher uses.
_BTL_ROOT = Path(__file__).resolve().parent.parent
if str(_BTL_ROOT) not in sys.path:
    sys.path.insert(0, str(_BTL_ROOT))

# Exit codes returned by ``main``.
EXIT_OK = 0
EXIT_TOKEN_MISSING = 2
EXIT_QT_BINDING_MISSING = 3
EXIT_QASYNC_MISSING = 4


# ---------------------------------------------------------------------------
# Qt binding probe
# ---------------------------------------------------------------------------
#
# The design pins PyQt5; the legacy code base still imports PyQt6 in
# places.  Probe in priority order so the entry point works under either
# binding.  When neither is installed we exit with a dedicated code so the
# deployer can distinguish "missing dependency" from "missing token".

def _import_qt():
    """Return ``(QApplication, Qt, binding_name)`` or raise ``ImportError``."""
    try:  # pragma: no cover - exercised at runtime only
        from PyQt5.QtWidgets import QApplication  # type: ignore
        from PyQt5.QtCore import Qt  # type: ignore
        from PyQt5.QtGui import QFont  # type: ignore

        return QApplication, Qt, QFont, "PyQt5"
    except Exception:  # pragma: no cover
        from PyQt6.QtWidgets import QApplication  # type: ignore
        from PyQt6.QtCore import Qt  # type: ignore
        from PyQt6.QtGui import QFont  # type: ignore

        return QApplication, Qt, QFont, "PyQt6"


# ---------------------------------------------------------------------------
# Token validation helper
# ---------------------------------------------------------------------------


def _validate_token_or_exit(token_path: Optional[str]) -> str:
    """Validate ``token_path`` and return the resolved path string.

    Prints the diagnostic to ``stderr`` and calls ``sys.exit(2)`` when
    the token file is missing, unreadable or empty (Req 12.2).
    """
    from client.config.settings import resolve_machine_token_path, validate_token_file

    if not token_path:
        print(
            "[client] Machine token path is not configured. "
            "Set MACHINE_TOKEN_PATH in your .env file.",
            file=sys.stderr,
        )
        sys.exit(EXIT_TOKEN_MISSING)

    resolved_path = resolve_machine_token_path(token_path)
    result = validate_token_file(resolved_path)
    if not result.ok:
        print(
            f"[client] Machine token file is not usable: {result.error}",
            file=sys.stderr,
        )
        sys.exit(EXIT_TOKEN_MISSING)

    # An empty token file passes the readability check but cannot
    # authenticate the connection; fail fast with the same exit code.
    try:
        if not resolved_path.read_text(encoding="utf-8").strip():
            print(
                f"[client] Machine token file is empty: {resolved_path}",
                file=sys.stderr,
            )
            sys.exit(EXIT_TOKEN_MISSING)
    except OSError as exc:
        print(
            f"[client] Failed to read machine token file {resolved_path}: {exc}",
            file=sys.stderr,
        )
        sys.exit(EXIT_TOKEN_MISSING)

    return str(resolved_path)


# ---------------------------------------------------------------------------
# qasync integration
# ---------------------------------------------------------------------------


def _install_qasync_loop(app):
    """Install a :class:`qasync.QEventLoop` and return ``(loop, run)``.

    ``run`` is a callable that takes a stop-future and runs the loop
    until the application exits.  We import ``qasync`` lazily so a unit
    test that exercises only ``_validate_token_or_exit`` does not require
    the optional dependency.
    """
    try:  # pragma: no cover - exercised at runtime only
        import qasync  # type: ignore
    except ImportError:
        print(
            "[client] qasync is required for the realtime client. "
            "Install it with `pip install qasync`.",
            file=sys.stderr,
        )
        sys.exit(EXIT_QASYNC_MISSING)

    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    def _run_until_quit(app_ref) -> int:
        """Run the qasync loop until ``app_ref`` emits ``aboutToQuit``."""
        stop_future = loop.create_future()

        def _on_quit() -> None:
            if not stop_future.done():
                stop_future.set_result(None)

        app_ref.aboutToQuit.connect(_on_quit)
        with loop:
            loop.run_until_complete(stop_future)
        return EXIT_OK

    return loop, _run_until_quit


# ---------------------------------------------------------------------------
# Theme loader (best-effort)
# ---------------------------------------------------------------------------


def _apply_theme(app) -> None:
    """Apply the global ``theme.qss`` stylesheet if it can be located.

    The stylesheet is shipped under ``client/app/views/theme.qss``.  We
    swallow any I/O error: a missing stylesheet must not prevent the
    lock screen from appearing - the customer would otherwise see a
    bare desktop while the operator investigates.
    """
    try:
        qss_path = Path(__file__).resolve().parent / "app" / "views" / "theme.qss"
        if qss_path.exists():
            app.setStyleSheet(qss_path.read_text(encoding="utf-8"))
    except OSError:
        logging.getLogger(__name__).debug(
            "Failed to load theme.qss; continuing with default styling",
            exc_info=True,
        )


# ---------------------------------------------------------------------------
# Main entry
# ---------------------------------------------------------------------------


def main(argv: Optional[list[str]] = None) -> int:
    """Run the Client_App.

    Returns the process exit code so this function can be used both from
    ``__main__`` and from test harnesses that prefer ``main()`` over
    ``sys.exit``.
    """
    argv = list(sys.argv[1:] if argv is None else argv)

    # ------------------------------------------------------------------
    # 1. Resolve runtime configuration and validate the token first so
    #    we exit cheaply when the deployment is misconfigured.
    # ------------------------------------------------------------------
    from client.config.settings import (
        ClientConfig,
        resolve_client_runtime_config,
    )

    runtime = resolve_client_runtime_config(argv)
    config = ClientConfig()

    rt_host = runtime.get("server_host") or config.rt_host
    rt_port = runtime.get("server_port") or config.rt_port
    token_path = os.environ.get("MACHINE_TOKEN_PATH") or config.machine_token_path

    token_path = _validate_token_or_exit(token_path)

    # ------------------------------------------------------------------
    # 2. Build the QApplication and integrate the qasync event loop.
    # ------------------------------------------------------------------
    try:
        QApplication, _Qt, QFont, _binding = _import_qt()
    except ImportError as exc:
        print(
            f"[client] No PyQt binding installed: {exc}",
            file=sys.stderr,
        )
        return EXIT_QT_BINDING_MISSING

    app = QApplication.instance() or QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    _apply_theme(app)

    loop, run_until_quit = _install_qasync_loop(app)

    # ------------------------------------------------------------------
    # 3. Construct the realtime collaborators.
    # ------------------------------------------------------------------
    from client.app.controllers.app_controller import AppController
    from client.app.models.client_state import ClientState
    from client.app.socket.client import (
        MachineTokenMissingError,
        SocketClient,
    )
    from client.app.views.in_session_panel import InSessionPanelView
    from client.app.views.lock_screen import LockScreenView
    from client.app.views.login_dialog import LoginDialog

    state = ClientState()

    try:
        socket_client = SocketClient.from_token_file(
            host=rt_host,
            port=rt_port,
            token_path=token_path,
        )
    except MachineTokenMissingError as exc:
        # ``from_token_file`` re-validates the token; convert any race
        # condition (file deleted between validate and read) into the
        # documented exit code so the contract is uniform.
        print(f"[client] {exc}", file=sys.stderr)
        return EXIT_TOKEN_MISSING

    lock_screen = LockScreenView(state=state)
    login_dialog = LoginDialog(parent=lock_screen)
    panel = InSessionPanelView(state=state)

    controller = AppController(
        state=state,
        socket=socket_client,
        lock_screen=lock_screen,
        panel=panel,
        login_dialog=login_dialog,
    )
    # Keep a strong reference to the controller so signal connections
    # are not garbage-collected while the loop is running.
    app._client_controller = controller  # type: ignore[attr-defined]

    # Show the lock screen up-front; the controller will switch to the
    # panel once a successful login_response is received.
    lock_screen.showFullScreen()

    # ------------------------------------------------------------------
    # 4. Start SocketClient.connect() under the qasync loop.
    # ------------------------------------------------------------------
    socket_client.start_async(loop=loop)

    # ------------------------------------------------------------------
    # 5. Stop the socket cleanly when Qt asks us to quit.
    # ------------------------------------------------------------------
    def _shutdown() -> None:
        try:
            asyncio.ensure_future(socket_client.disconnect(), loop=loop)
        except Exception:  # noqa: BLE001 - best-effort shutdown
            logging.getLogger(__name__).debug(
                "socket_client.disconnect() failed during shutdown",
                exc_info=True,
            )

    app.aboutToQuit.connect(_shutdown)

    return run_until_quit(app)


if __name__ == "__main__":
    sys.exit(main())
