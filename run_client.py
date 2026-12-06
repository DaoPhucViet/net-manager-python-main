"""
Client entry point for the legacy Giaodien TCP client.

Usage (from repo root):
    py run_client.py
    py run_client.py --server-host <RADMIN_IP> --server-port 9999
"""
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    """Run Giaodien/Client against the TCP JSON-lines backend."""
    from client.app.views.giaodien_client_bridge import run_client_with_backend

    return run_client_with_backend(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
