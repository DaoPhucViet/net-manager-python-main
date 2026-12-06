"""
Run Server - khoi dong Server Dashboard PyQt6 va TCP Socket Server.

Mac dinh Server bind 0.0.0.0:9999 de Client tu may khac trong Radmin VPN
co the ket noi toi IP Radmin VPN cua may Server.
"""
from __future__ import annotations

import argparse
import os
import sys

# Set terminal encoding to UTF-8 to prevent UnicodeEncodeError on Windows
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# Add BTL_PY root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Game Cafe Manager Server")
    parser.add_argument(
        "--host",
        "--server-host",
        dest="host",
        default=os.getenv("SERVER_BIND_HOST", "0.0.0.0"),
        help="Host de bind TCP server. Mac dinh 0.0.0.0 de nhan ket noi tu Radmin VPN/LAN.",
    )
    parser.add_argument(
        "--port",
        "--server-port",
        dest="port",
        type=int,
        default=int(os.getenv("SERVER_PORT", "9999")),
        help="Port TCP server.",
    )
    return parser.parse_known_args(argv)[0]


def main(argv=None):
    args = _parse_args(argv)
    print("=" * 60)
    print("GAME CAFE MANAGER - SERVER DASHBOARD")
    print("=" * 60)
    if args.host in {"localhost", "127.0.0.1", "::1"}:
        print("WARN: Khong bind localhost cho Server. Tu dong doi sang 0.0.0.0 de may Client qua Radmin VPN ket noi duoc.")
        args.host = "0.0.0.0"
    elif args.host != "0.0.0.0":
        print(f"WARN: Server nen bind 0.0.0.0 thay vi {args.host}. Tu dong doi sang 0.0.0.0.")
        args.host = "0.0.0.0"

    print(f"Socket bind: {args.host}:{args.port}")
    server_ip = os.getenv("SERVER_RADMIN_IP", os.getenv("SERVER_HOST", "26.139.136.59"))
    print(f"Client may khac ket noi toi IP Radmin VPN cua Server: {server_ip}:{args.port}")
    print("Khong dung localhost khi Client chay tren may khac.")

    from server.app.views.giaodien_bridge import run_with_backend

    return run_with_backend(server_host=args.host, server_port=args.port)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
