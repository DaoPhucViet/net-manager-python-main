"""Unit tests for ``client.main`` (task 15.2).

The entry point pulls in PyQt and qasync at runtime; these tests focus
on the parts that can be exercised without a real Qt event loop:

* ``_validate_token_or_exit`` exits with code 2 when the token file is
  missing, unreadable or empty (Req 12.2).
* ``_validate_token_or_exit`` returns the path string when the token
  file is present and non-empty.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from client.main import (  # noqa: E402
    EXIT_TOKEN_MISSING,
    _validate_token_or_exit,
)


pytestmark = pytest.mark.unit


def test_validate_token_or_exit_missing_path_uses_exit_code_2(capsys):
    with pytest.raises(SystemExit) as excinfo:
        _validate_token_or_exit("")

    assert excinfo.value.code == EXIT_TOKEN_MISSING
    captured = capsys.readouterr()
    assert "Machine token" in captured.err


def test_validate_token_or_exit_missing_file_uses_exit_code_2(tmp_path, capsys):
    missing = tmp_path / "absent.token"
    with pytest.raises(SystemExit) as excinfo:
        _validate_token_or_exit(str(missing))

    assert excinfo.value.code == EXIT_TOKEN_MISSING
    assert "not usable" in capsys.readouterr().err


def test_validate_token_or_exit_empty_file_uses_exit_code_2(tmp_path, capsys):
    token_file = tmp_path / "empty.token"
    token_file.write_text("   \n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        _validate_token_or_exit(str(token_file))

    assert excinfo.value.code == EXIT_TOKEN_MISSING
    assert "empty" in capsys.readouterr().err


def test_validate_token_or_exit_returns_path_for_valid_file(tmp_path):
    token_file = tmp_path / "machine.token"
    token_file.write_text("abcdef0123456789", encoding="utf-8")

    resolved = _validate_token_or_exit(str(token_file))

    assert Path(resolved) == token_file
