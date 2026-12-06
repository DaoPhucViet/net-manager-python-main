"""Server-side configuration loaded from environment variables.

This module is part of task 1.2 of the game-cafe-system-revamp spec. It exposes:

* ``ServerConfig`` — a frozen dataclass with the canonical fields described in
  the design document (``db_dsn``, ``rt_host``, ``rt_port``, ``openai_api_key``,
  ``ai_summary_enabled``).
* ``mask`` — masks all but the last four characters of a secret value, used by
  the dashboard's Configuration page (Requirement 12.3).
* ``validate_token_file`` — verifies that a path points at a readable file,
  returning a ``Result`` object (Requirement 12.2).

Environment variables are loaded via ``python-dotenv`` from the package-local
``.env`` file. Any caller that needs additional layered loading (CLI overrides
etc.) should resolve those values before constructing ``ServerConfig``.

Legacy class-level attributes (``DB_SERVER``, ``DB_NAME``, ``HOST``, ``PORT``,
...) are preserved as ``ClassVar`` declarations so that existing code in
``server/database/db.py`` keeps working until those modules are rewritten in
later tasks. Fresh code should depend only on the dataclass fields.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Optional, Union

try:  # python-dotenv is pinned in server/requirements.txt
    from dotenv import load_dotenv as _load_dotenv
except Exception:  # pragma: no cover - fallback when dotenv is not installed
    _load_dotenv = None


# ---------------------------------------------------------------------------
# .env loading
# ---------------------------------------------------------------------------
_CONFIG_DIR = Path(__file__).parent


def _load_env_file(path: Path) -> None:
    """Load environment variables from ``path`` if it exists.

    Prefers ``python-dotenv``; falls back to a tiny inline parser when the
    library is missing so the module still works in minimal environments
    (for example, during property-test discovery before dependencies are
    installed).
    """
    if not path.exists():
        return

    if _load_dotenv is not None:
        # ``override=False`` keeps any value already set in the real environment.
        _load_dotenv(path, override=False)
        return

    try:
        with path.open("r", encoding="utf-8") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    except OSError as exc:  # pragma: no cover - defensive logging only
        print(f"[ServerConfig] Failed to read env file {path}: {exc}")


_load_env_file(_CONFIG_DIR / ".env")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value in (None, ""):
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Result:
    """Outcome of a validation helper such as :func:`validate_token_file`."""

    ok: bool
    error: Optional[str] = None


def mask(secret: str) -> str:
    """Mask all but the last four characters of ``secret``.

    The helper is used both by the Server Dashboard Configuration page
    (Requirement 12.3) and by debug logging that must never leak secrets.

    * ``None`` is treated as an empty string and returns ``""``.
    * Short secrets (length < 4) are fully redacted with ``*``.
    * Otherwise every character except the last four is replaced with ``*``.
    """
    if secret is None:
        return ""
    text = str(secret)
    length = len(text)
    if length == 0:
        return ""
    if length < 4:
        return "*" * length
    return ("*" * (length - 4)) + text[-4:]


def validate_token_file(path: Union[str, os.PathLike, Path, None]) -> Result:
    """Validate that ``path`` references an existing, readable file.

    Returns ``Result(ok=True)`` only when:

    * ``path`` is not ``None`` / empty;
    * the path resolves to an existing entry;
    * the entry is a regular file;
    * the current process can open the file for reading.

    Otherwise returns ``Result(ok=False, error=...)`` describing the failure
    reason without raising.
    """
    if path is None or (isinstance(path, str) and path.strip() == ""):
        return Result(ok=False, error="Token file path is empty")

    try:
        candidate = Path(path)
    except TypeError as exc:
        return Result(ok=False, error=f"Invalid token file path: {exc}")

    if not candidate.exists():
        return Result(ok=False, error=f"Token file not found: {candidate}")
    if not candidate.is_file():
        return Result(ok=False, error=f"Token path is not a file: {candidate}")

    try:
        # Open and read a single byte to confirm readability without loading
        # the whole file. This catches permission errors on Windows/Linux.
        with candidate.open("rb") as handle:
            handle.read(1)
    except OSError as exc:
        return Result(ok=False, error=f"Token file is not readable: {exc}")

    return Result(ok=True)


# ---------------------------------------------------------------------------
# Server configuration
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ServerConfig:
    """Canonical server-side configuration loaded from environment variables.

    Fields mirror the design document. Defaults come from environment
    variables loaded above, so ``ServerConfig()`` produces a fully-populated
    instance suitable for production use.
    """

    db_dsn: str = field(default_factory=lambda: _env("DB_DSN", ""))
    rt_host: str = field(default_factory=lambda: _env("RT_HOST", "0.0.0.0"))
    rt_port: int = field(default_factory=lambda: _env_int("RT_PORT", 9999))
    openai_api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY", ""))
    ai_summary_enabled: bool = field(
        default_factory=lambda: _env_bool("AI_SUMMARY_ENABLED", False)
    )

    # ------------------------------------------------------------------
    # Legacy ClassVar shim — kept until tasks 3.1 and 5.x rewrite callers.
    # New code MUST depend only on the dataclass fields above.
    # ------------------------------------------------------------------
    SERVER_IP: ClassVar[str] = _env(
        "SERVER_RADMIN_IP", _env("SERVER_HOST", "26.139.136.59")
    )
    HOST: ClassVar[str] = _env("SERVER_BIND_HOST", "0.0.0.0")
    PORT: ClassVar[int] = _env_int("SERVER_PORT", 9999)
    BUFFER_SIZE: ClassVar[int] = 4096
    ENCODING: ClassVar[str] = "utf-8"
    CLIENT_TIMEOUT: ClassVar[int] = 300
    HEARTBEAT_INTERVAL: ClassVar[int] = 30
    DB_SERVER: ClassVar[str] = _env("DB_SERVER", "LAPTOP-J7PTMR4C")
    DB_NAME: ClassVar[str] = _env("DB_NAME", "QUANLYQUANGAME")
    DB_DRIVER: ClassVar[str] = _env("DB_DRIVER", "ODBC Driver 17 for SQL Server")
    SESSION_CHECK_INTERVAL: ClassVar[int] = 1
    MIN_RECHARGE_AMOUNT: ClassVar[int] = 10000
    DEFAULT_VIP_RATE: ClassVar[int] = 8000
    DEFAULT_NORMAL_RATE: ClassVar[int] = 5000


@dataclass(frozen=True)
class ClientConfig:
    """Client-side configuration mirror used by the Configuration page.

    The server keeps its own snapshot of the client configuration so that
    operators can audit what each connected machine is expected to read.
    Client processes load the equivalent dataclass from
    ``client/config/settings.py``.
    """

    rt_host: str = field(default_factory=lambda: _env("RT_HOST", "26.139.136.59"))
    rt_port: int = field(default_factory=lambda: _env_int("RT_PORT", 9999))
    machine_token_path: str = field(
        default_factory=lambda: _env("MACHINE_TOKEN_PATH", "")
    )

    # Legacy ClassVar shim — preserved for client_ui_runner / fullscreen_login.
    SERVER_HOST: ClassVar[str] = _env(
        "CLIENT_SERVER_HOST", _env("SERVER_HOST", "26.139.136.59")
    )
    SERVER_PORT: ClassVar[int] = _env_int(
        "CLIENT_SERVER_PORT", _env_int("SERVER_PORT", 9999)
    )
    FULLSCREEN_MODE: ClassVar[bool] = True
    LOCK_SCREEN_COLOR: ClassVar[str] = "#1a1a2e"
    CONNECTION_TIMEOUT: ClassVar[int] = 10
    RECONNECT_DELAY: ClassVar[int] = 5
    MAX_RECONNECT_ATTEMPTS: ClassVar[int] = 3


# Module-level singletons used by legacy code. New code should construct its
# own instance via ``ServerConfig()`` / ``ClientConfig()``.
server_config = ServerConfig()
client_config = ClientConfig()


__all__ = [
    "ClientConfig",
    "Result",
    "ServerConfig",
    "client_config",
    "mask",
    "server_config",
    "validate_token_file",
]
