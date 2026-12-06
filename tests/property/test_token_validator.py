"""Property-based tests for ``server.config.settings.validate_token_file``.

Implements **Property 26: Token file validator** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 12.2

The property states that for any path ``P``, ``validate_token_file(P)``
returns ``Result(ok=True)`` if and only if ``P`` references an existing,
readable regular file; otherwise it returns ``Result(ok=False)`` with a
non-empty error string.
"""
from __future__ import annotations

import os
import string
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.config.settings import Result, validate_token_file


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------
# Path-segment characters that are safe across Windows and POSIX so that the
# generated paths can actually be created on disk for the readable branch.
_SAFE_NAME_CHARS = string.ascii_letters + string.digits + "_-."

# A relative file name (one segment, never empty, no separators).
_safe_filename = st.text(
    alphabet=_SAFE_NAME_CHARS,
    min_size=1,
    max_size=24,
).filter(lambda s: s not in {".", ".."})

# Arbitrary path-like strings that may or may not exist on disk. We mix in
# absolute paths, relative paths, paths with separators and paths with
# unicode to broaden coverage of the "does not exist" branch.
_arbitrary_paths = st.one_of(
    st.text(min_size=1, max_size=64),
    st.text(alphabet=_SAFE_NAME_CHARS + "/\\", min_size=1, max_size=48),
    st.builds(
        lambda parts: os.sep.join(parts),
        st.lists(_safe_filename, min_size=1, max_size=4),
    ),
)

# Bytes-of-content that may be written into the readable file.
_file_contents = st.binary(min_size=0, max_size=256)


# ---------------------------------------------------------------------------
# Property 26: validate_token_file is correct iff file exists and is readable
# ---------------------------------------------------------------------------
@pytest.mark.property
@given(filename=_safe_filename, contents=_file_contents)
@settings(
    max_examples=75,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_existing_readable_file_returns_ok(
    tmp_path: Path, filename: str, contents: bytes
) -> None:
    """Validates: Requirements 12.2

    For any readable regular file materialised through ``tmp_path``,
    ``validate_token_file`` returns ``Result(ok=True, error=None)``.
    """
    target = tmp_path / filename
    target.write_bytes(contents)

    result = validate_token_file(target)

    assert isinstance(result, Result)
    assert result.ok is True
    assert result.error is None


@pytest.mark.property
@given(path=_arbitrary_paths)
@settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_nonexistent_path_returns_failure(tmp_path: Path, path: str) -> None:
    """Validates: Requirements 12.2

    For any path that does not resolve to an existing file under the
    isolated ``tmp_path``, ``validate_token_file`` must return
    ``Result(ok=False)`` with a non-empty error string.
    """
    # Anchor the generated path inside ``tmp_path`` so the test never touches
    # files outside its sandbox while still exercising arbitrary path shapes.
    candidate = tmp_path / "missing" / path

    if candidate.exists():
        # Hypothesis happened to generate a path that resolves to an existing
        # entry (e.g. the tmp_path directory itself via "."). Skip the
        # negative branch in that rare case rather than fight the OS.
        return

    result = validate_token_file(candidate)

    assert isinstance(result, Result)
    assert result.ok is False
    assert isinstance(result.error, str)
    assert result.error != ""


@pytest.mark.property
@given(name=_safe_filename)
@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_directory_path_returns_failure(tmp_path: Path, name: str) -> None:
    """Validates: Requirements 12.2

    A path that resolves to an existing directory (not a regular file) is
    not a valid token file and must produce ``ok=False`` with a non-empty
    error message.
    """
    directory = tmp_path / name
    directory.mkdir(exist_ok=True)

    result = validate_token_file(directory)

    assert result.ok is False
    assert isinstance(result.error, str)
    assert result.error != ""


@pytest.mark.property
@given(blank=st.sampled_from(["", "   ", "\t", "\n"]))
@settings(max_examples=10, deadline=None)
def test_empty_or_blank_path_returns_failure(blank: str) -> None:
    """Validates: Requirements 12.2

    ``None`` and empty/whitespace-only strings cannot reference a token file
    and must therefore yield ``ok=False`` with a descriptive error.
    """
    result = validate_token_file(blank if blank.strip() == "" else blank)
    # Whitespace-only strings reach Path() and become a non-existent path,
    # which still must return ok=False with an error string.
    assert result.ok is False
    assert isinstance(result.error, str)
    assert result.error != ""


@pytest.mark.property
def test_none_path_returns_failure() -> None:
    """Validates: Requirements 12.2

    ``None`` is explicitly rejected with a non-empty error string.
    """
    result = validate_token_file(None)
    assert result.ok is False
    assert isinstance(result.error, str)
    assert result.error != ""
