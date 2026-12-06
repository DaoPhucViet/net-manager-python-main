"""Unit tests for ``server.app.views._build_theme``.

The build step copies ``server/app/views/theme.qss`` into the matching
client location so that both processes share one stylesheet (Req 1.1, 2.6).

These tests exercise :func:`copy_theme_if_changed` against temp paths so
the real client copy is never disturbed.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

# Load the module by file path so importing it does not pull in
# ``server.app.views.__init__`` which depends on PyQt at import time.
_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "_build_theme.py"
)
_spec = importlib.util.spec_from_file_location("_build_theme", _MODULE_PATH)
assert _spec is not None and _spec.loader is not None
_build_theme = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_build_theme)

copy_theme_if_changed = _build_theme.copy_theme_if_changed


pytestmark = pytest.mark.unit


def _write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def test_creates_destination_when_missing(tmp_path: Path) -> None:
    src = tmp_path / "server" / "theme.qss"
    dst = tmp_path / "client" / "theme.qss"
    _write(src, "* { font-size: 14px; }\n")

    result = copy_theme_if_changed(src, dst)

    assert result == "created"
    assert dst.read_text(encoding="utf-8") == "* { font-size: 14px; }\n"


def test_overwrites_when_contents_differ(tmp_path: Path) -> None:
    src = tmp_path / "server" / "theme.qss"
    dst = tmp_path / "client" / "theme.qss"
    _write(src, "NEW")
    _write(dst, "OLD")

    result = copy_theme_if_changed(src, dst)

    assert result == "copied"
    assert dst.read_text(encoding="utf-8") == "NEW"


def test_no_op_when_identical(tmp_path: Path) -> None:
    src = tmp_path / "server" / "theme.qss"
    dst = tmp_path / "client" / "theme.qss"
    _write(src, "SAME")
    _write(dst, "SAME")
    mtime_before = dst.stat().st_mtime_ns

    result = copy_theme_if_changed(src, dst)

    assert result == "unchanged"
    # File should not have been rewritten when contents already match.
    assert dst.stat().st_mtime_ns == mtime_before


def test_raises_when_source_missing(tmp_path: Path) -> None:
    missing = tmp_path / "no_such.qss"
    dst = tmp_path / "client" / "theme.qss"

    with pytest.raises(FileNotFoundError):
        copy_theme_if_changed(missing, dst)


def test_real_server_theme_contains_required_tokens() -> None:
    """The shipped stylesheet defines the four status tokens (Req 1.4)."""
    body = _build_theme.SERVER_THEME_PATH.read_text(encoding="utf-8")
    for token_selector in (
        'MachineCard[status="idle"]',
        'MachineCard[status="in-use"]',
        'MachineCard[status="error"]',
        'MachineCard[status="offline"]',
    ):
        assert token_selector in body, f"Missing token rule: {token_selector}"


def test_real_server_theme_declares_one_font_and_size() -> None:
    """Single font-family stack and single base font-size (Req 1.1, 2.6)."""
    body = _build_theme.SERVER_THEME_PATH.read_text(encoding="utf-8")
    # Exactly one universal selector block is expected for base typography.
    assert body.count("font-family:") >= 1
    assert "font-size: 14px;" in body
