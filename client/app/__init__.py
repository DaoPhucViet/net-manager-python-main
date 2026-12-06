"""
Client App Package.

Public API is exposed lazily so that importing a single submodule (for
example ``client.app.models.client_state``) does not eagerly import the
controller or socket layers, which depend on PyQt and python-socketio.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

__all__ = ["AppController", "ClientState", "SocketClient", "main"]


if TYPE_CHECKING:  # pragma: no cover - import-time hints only
    from client.app.controllers.app_controller import AppController
    from client.app.models.client_state import ClientState
    from client.app.socket.client import SocketClient


def __getattr__(name: str) -> Any:
    if name == "ClientState":
        from client.app.models.client_state import ClientState

        return ClientState
    if name == "AppController":
        from client.app.controllers.app_controller import AppController

        return AppController
    if name == "SocketClient":
        from client.app.socket.client import SocketClient

        return SocketClient
    raise AttributeError(f"module 'client.app' has no attribute {name!r}")


def main():
    """Main entry point cho Client UI."""
    from client.app.views.client_ui_runner import main as run

    return run()
