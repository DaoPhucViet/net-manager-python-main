"""Client views package.

``ClientUiRunner`` pulls in PyQt6 at import time, which is undesirable for
modules that only need a sibling submodule (e.g. ``key_blocker``) and on
test environments where Qt is not installed. We therefore expose
``ClientUiRunner`` lazily via ``__getattr__`` so ``from client.app.views
import ClientUiRunner`` still works while ``from client.app.views import
key_blocker`` (and similar submodule imports) remain dependency-free.
"""
from __future__ import annotations

__all__ = ["ClientUiRunner"]


def __getattr__(name):  # type: ignore[no-redef]
    if name == "ClientUiRunner":
        from .client_ui_runner import ClientUiRunner

        return ClientUiRunner
    raise AttributeError(f"module 'client.app.views' has no attribute {name!r}")
