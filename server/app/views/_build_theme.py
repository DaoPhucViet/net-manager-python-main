"""Build step that mirrors ``theme.qss`` from the server views package
into the client views package.

The server copy at ``server/app/views/theme.qss`` is the single source of
truth for the global stylesheet (Req 1.1, 1.4, 2.6). The client must use the
exact same stylesheet so that fonts and design tokens stay aligned across
both processes (Req 2.6).

This module exposes :func:`copy_theme_if_changed` which copies the server
file to the client location only when the contents differ. It is safe to
call from ``server/main.py`` at startup; it is also runnable as a script::

    python -m server.app.views._build_theme

The function returns the action it performed so callers (and tests) can
assert behaviour without inspecting the filesystem twice.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Literal

# Resolve the two canonical locations relative to this file so the build
# step works regardless of the current working directory.
_THIS_FILE = Path(__file__).resolve()
SERVER_THEME_PATH: Path = _THIS_FILE.parent / "theme.qss"
CLIENT_THEME_PATH: Path = (
    _THIS_FILE.parents[3] / "client" / "app" / "views" / "theme.qss"
)

CopyResult = Literal["copied", "unchanged", "created"]


def _digest(path: Path) -> str | None:
    """Return the SHA-256 hex digest of ``path`` or ``None`` if missing."""
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_theme_if_changed(
    source: Path = SERVER_THEME_PATH,
    destination: Path = CLIENT_THEME_PATH,
) -> CopyResult:
    """Copy ``source`` to ``destination`` when the contents differ.

    Returns:
        ``"created"`` if the destination did not exist,
        ``"copied"`` if it existed but had different contents,
        ``"unchanged"`` if both files are byte-identical.

    Raises:
        FileNotFoundError: if ``source`` is missing — the server copy is the
            authoritative version, so its absence is a hard error.
    """
    if not source.is_file():
        raise FileNotFoundError(f"Source theme stylesheet not found: {source}")

    destination.parent.mkdir(parents=True, exist_ok=True)

    src_digest = _digest(source)
    dst_digest = _digest(destination)

    if dst_digest is None:
        shutil.copyfile(source, destination)
        return "created"
    if src_digest != dst_digest:
        shutil.copyfile(source, destination)
        return "copied"
    return "unchanged"


def main() -> None:
    result = copy_theme_if_changed()
    print(f"theme.qss -> {CLIENT_THEME_PATH} ({result})")


if __name__ == "__main__":
    main()
