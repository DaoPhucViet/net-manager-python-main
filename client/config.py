"""Client Configuration compatibility module."""
import socket
from pathlib import Path

try:
    from client.config.settings import client_config, resolve_client_runtime_config
except Exception:  # pragma: no cover
    client_config = None
    resolve_client_runtime_config = None

BASE_DIR = Path(__file__).parent.parent

SERVER_HOST = getattr(client_config, "SERVER_HOST", "26.139.136.59")
SERVER_PORT = int(getattr(client_config, "SERVER_PORT", 9999))
DEFAULT_COMPUTER_ID = int(getattr(client_config, "COMPUTER_ID", 0))
DEFAULT_COMPUTER_NAME = getattr(
    client_config,
    "COMPUTER_NAME",
    f"PC-{DEFAULT_COMPUTER_ID:02d}" if DEFAULT_COMPUTER_ID else (socket.gethostname() or "CLIENT-LOCAL"),
)

WINDOW_WIDTH = 1024
WINDOW_HEIGHT = 768
WINDOW_TITLE = "Quan Game - May tram"

SESSION_UPDATE_INTERVAL = 1000
HEARTBEAT_INTERVAL = getattr(client_config, "HEARTBEAT_INTERVAL", 30)
CONNECTION_TIMEOUT = getattr(client_config, "CONNECTION_TIMEOUT", 10)

ENABLE_CHAT = True
ENABLE_ORDER = True
ENABLE_BROADCAST = True

THEME_DARK = True
ACCENT_COLOR = "#00d4ff"
