"""Client-side configuration loaded from environment variables.

Part of task 1.2 of the game-cafe-system-revamp spec. The module exposes:

* :class:`ClientConfig` — frozen dataclass with the canonical fields
  (``rt_host``, ``rt_port``, ``machine_token_path``).
* :func:`mask` — masks every character of a secret except the last four.
* :func:`validate_token_file` — checks that a path resolves to a readable
  file, returning a :class:`Result`.

Loading order for connection-related values (legacy ``ClientConfig``
class attributes and :func:`resolve_client_runtime_config`):

1. Command-line flags (``--server-host``, ``--server-port`` ...).
2. Environment variables / ``.env`` file values.
3. Hard-coded defaults (Radmin VPN sample IP).

The client-side ``Server*`` defaults remain in place because the existing
launcher modules import them. New code should depend on the dataclass.
"""
from __future__ import annotations

import argparse
import os
import socket
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Iterable, Optional, Union

try:  # python-dotenv pinned in BTL_PY/server/requirements.txt and shared with client.
    from dotenv import load_dotenv as _load_dotenv
except Exception:  # pragma: no cover - fallback when dotenv is unavailable
    _load_dotenv = None


DEFAULT_SERVER_HOST = "26.139.136.59"
DEFAULT_SERVER_PORT = 9999


def _load_env_file(path: Path) -> None:
    """Load environment variables from ``path`` if it exists.

    Uses ``python-dotenv`` when available; otherwise falls back to a small
    inline parser so the module works in test environments without the
    optional dependency installed.
    """
    if not path.exists():
        return

    if _load_dotenv is not None:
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
        print(f"[ClientConfig] Failed to read env file {path}: {exc}")


_CONFIG_DIR = Path(__file__).parent
_BTL_ROOT = _CONFIG_DIR.parents[1]
_load_env_file(_BTL_ROOT / ".env")
_load_env_file(_CONFIG_DIR / ".env")

DEFAULT_MACHINE_TOKEN_PATH = str(_CONFIG_DIR.parent / "machine_token.txt")


def _default_computer_name() -> str:
    """Use the workstation hostname when no explicit machine is configured."""
    hostname = (
        os.getenv("COMPUTERNAME")
        or os.getenv("HOSTNAME")
        or socket.gethostname()
        or ""
    )
    hostname = str(hostname).strip().replace(" ", "-")
    return hostname or "CLIENT-LOCAL"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _first_env(*names: str, default: Optional[str] = None) -> Optional[str]:
    for name in names:
        value = os.getenv(name)
        if value not in (None, ""):
            return value
    return default


def _first_env_int(*names: str, default: int) -> int:
    value = _first_env(*names)
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Result:
    """Outcome of a validation helper such as :func:`validate_token_file`."""

    ok: bool
    error: Optional[str] = None


def mask(secret: str) -> str:
    """Mask all but the last four characters of ``secret``.

    Mirrors :func:`server.config.settings.mask` so that both packages can be
    imported independently without cross-dependencies.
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


def resolve_machine_token_path(path: Union[str, os.PathLike, Path, None]) -> Path:
    """Resolve a machine-token path from cwd or the ``client/`` package directory."""
    if path is None or (isinstance(path, str) and path.strip() == ""):
        path = DEFAULT_MACHINE_TOKEN_PATH

    candidate = Path(path)
    candidates = [candidate] if candidate.is_absolute() else [
        Path.cwd() / candidate,
        _CONFIG_DIR.parent / candidate,
        _CONFIG_DIR.parent / candidate.name,
        Path(DEFAULT_MACHINE_TOKEN_PATH),
    ]
    for item in candidates:
        if item.is_file():
            return item.resolve()
    return candidates[0].resolve()


def validate_token_file(path: Union[str, os.PathLike, Path, None]) -> Result:
    """Validate that ``path`` references an existing, readable file."""
    if path is None or (isinstance(path, str) and path.strip() == ""):
        return Result(ok=False, error="Token file path is empty")

    try:
        candidate = resolve_machine_token_path(path)
    except TypeError as exc:
        return Result(ok=False, error=f"Invalid token file path: {exc}")

    if not candidate.exists():
        return Result(ok=False, error=f"Token file not found: {candidate}")
    if not candidate.is_file():
        return Result(ok=False, error=f"Token path is not a file: {candidate}")

    try:
        with candidate.open("rb") as handle:
            handle.read(1)
    except OSError as exc:
        return Result(ok=False, error=f"Token file is not readable: {exc}")

    return Result(ok=True)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--server-host", dest="server_host")
    parser.add_argument("--server-port", dest="server_port", type=int)
    parser.add_argument("--computer-id", dest="computer_id", type=int)
    parser.add_argument("--computer-name", dest="computer_name")
    parser.add_argument(
        "--no-fullscreen",
        dest="use_fullscreen",
        action="store_false",
        default=None,
    )
    return parser


def resolve_client_runtime_config(argv: Optional[Iterable[str]] = None) -> dict:
    """Resolve runtime configuration from CLI -> env -> defaults."""
    args, _unknown = _build_arg_parser().parse_known_args(list(argv or []))

    env_computer_id = _first_env("COMPUTER_ID", "CLIENT_COMPUTER_ID")
    env_computer_name = _first_env("COMPUTER_NAME", "CLIENT_COMPUTER_NAME")
    has_explicit_machine = (
        args.computer_id is not None
        or bool(args.computer_name)
        or env_computer_id not in (None, "")
        or env_computer_name not in (None, "")
    )
    computer_id = (
        args.computer_id
        if args.computer_id is not None
        else _first_env_int("COMPUTER_ID", "CLIENT_COMPUTER_ID", default=0)
    )
    configured_name = args.computer_name or env_computer_name
    if configured_name:
        computer_name = configured_name
    elif computer_id:
        computer_name = f"PC-{computer_id:02d}"
    else:
        computer_name = ""
    auto_select_computer = not has_explicit_machine and not computer_id and not computer_name

    return {
        "server_host": args.server_host
        or _first_env("CLIENT_SERVER_HOST", "SERVER_HOST", default=DEFAULT_SERVER_HOST),
        "server_port": args.server_port
        or _first_env_int(
            "CLIENT_SERVER_PORT", "SERVER_PORT", default=DEFAULT_SERVER_PORT
        ),
        "computer_id": computer_id,
        "computer_name": computer_name,
        "auto_select_computer": auto_select_computer,
        "use_fullscreen": True if args.use_fullscreen is None else bool(args.use_fullscreen),
    }


# ---------------------------------------------------------------------------
# Client configuration dataclass
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ClientConfig:
    """Canonical client-side configuration.

    Fields match the design document. Default values come from environment
    variables / ``.env`` so that ``ClientConfig()`` produces a fully-populated
    instance ready for use.
    """

    rt_host: str = field(
        default_factory=lambda: _first_env(
            "RT_HOST",
            "CLIENT_SERVER_HOST",
            "SERVER_HOST",
            default=DEFAULT_SERVER_HOST,
        )
        or DEFAULT_SERVER_HOST
    )
    rt_port: int = field(
        default_factory=lambda: _first_env_int(
            "RT_PORT",
            "CLIENT_SERVER_PORT",
            "SERVER_PORT",
            default=DEFAULT_SERVER_PORT,
        )
    )
    machine_token_path: str = field(
        default_factory=lambda: _first_env(
            "MACHINE_TOKEN_PATH",
            default=DEFAULT_MACHINE_TOKEN_PATH,
        )
        or DEFAULT_MACHINE_TOKEN_PATH
    )

    # ------------------------------------------------------------------
    # Legacy ClassVar shim — kept so that existing code in
    # client/app/socket/client.py and client/app/views/* keeps working
    # until task 10.x migrates them to use dataclass fields.
    # ------------------------------------------------------------------
    SERVER_HOST: ClassVar[str] = _first_env(
        "CLIENT_SERVER_HOST", "SERVER_HOST", default=DEFAULT_SERVER_HOST
    ) or DEFAULT_SERVER_HOST
    SERVER_PORT: ClassVar[int] = _first_env_int(
        "CLIENT_SERVER_PORT", "SERVER_PORT", default=DEFAULT_SERVER_PORT
    )

    BUFFER_SIZE: ClassVar[int] = 4096
    ENCODING: ClassVar[str] = "utf-8"
    CONNECTION_TIMEOUT: ClassVar[int] = 10
    REGISTER_TIMEOUT: ClassVar[int] = 10
    RECONNECT_DELAY: ClassVar[int] = 5
    MAX_RECONNECT_ATTEMPTS: ClassVar[int] = 3
    HEARTBEAT_INTERVAL: ClassVar[int] = 30

    COMPUTER_ID: ClassVar[int] = _first_env_int(
        "COMPUTER_ID", "CLIENT_COMPUTER_ID", default=0
    )
    COMPUTER_NAME: ClassVar[str] = _first_env(
        "COMPUTER_NAME",
        "CLIENT_COMPUTER_NAME",
    ) or (f"PC-{COMPUTER_ID:02d}" if COMPUTER_ID else _default_computer_name())

    FULLSCREEN_MODE: ClassVar[bool] = True
    WINDOW_WIDTH: ClassVar[int] = 1920
    WINDOW_HEIGHT: ClassVar[int] = 1080

    LOCK_SCREEN_BG: ClassVar[str] = "#1a1a2e"
    LOCK_SCREEN_TEXT: ClassVar[str] = "#ffffff"
    PRIMARY_COLOR: ClassVar[str] = "#00d4ff"
    SUCCESS_COLOR: ClassVar[str] = "#00ff88"
    WARNING_COLOR: ClassVar[str] = "#ffaa00"
    DANGER_COLOR: ClassVar[str] = "#ff4444"


client_config = ClientConfig()


__all__ = [
    "ClientConfig",
    "Result",
    "client_config",
    "mask",
    "resolve_client_runtime_config",
    "resolve_machine_token_path",
    "validate_token_file",
]
