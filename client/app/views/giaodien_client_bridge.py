"""
Giaodien Client Bridge - chạy client PyQt6 với backend socket.

Luồng này không hard-code localhost. Cấu hình Server được lấy theo thứ tự:
CLI (--server-host/--server-port) -> env/.env -> default Radmin VPN trong client/config/settings.py.
"""
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BTL_ROOT = PROJECT_ROOT.parent
for path in (PROJECT_ROOT, BTL_ROOT):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)


def run_client_with_backend(argv=None):
    """Chạy Client với Giaodien/Client + Backend + Fullscreen Login."""
    argv = list(sys.argv if argv is None else argv)

    print("=" * 60)
    print("🎮 GAME CAFE MANAGER - CLIENT")
    print("=" * 60)

    from client.config.settings import resolve_client_runtime_config
    runtime_config = resolve_client_runtime_config(argv[1:])
    computer_id = runtime_config["computer_id"]
    computer_name = runtime_config["computer_name"]
    server_host = runtime_config["server_host"]
    server_port = runtime_config["server_port"]
    use_fullscreen = runtime_config["use_fullscreen"]
    auto_select_computer = runtime_config.get("auto_select_computer", False)

    print("\n📋 Config:")
    print(f"   Computer: {'auto-select empty machine' if auto_select_computer else computer_name} (ID: {computer_id})")
    print(f"   Server: {server_host}:{server_port}")
    print(f"   Fullscreen Login: {use_fullscreen}")
    if server_host in {"localhost", "127.0.0.1", "::1"}:
        print("   ⚠️ localhost chỉ dùng khi Client và Server cùng máy. Qua Radmin VPN hãy truyền --server-host <IP_RADMIN_SERVER>.")

    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QFont
    from client.app.views.client_ui_runner import ClientUiRunner

    app = QApplication(argv)
    app.setFont(QFont("Segoe UI", 10))

    runner = ClientUiRunner(
        app,
        computer_id=computer_id,
        computer_name=computer_name,
        server_host=server_host,
        server_port=server_port,
        use_fullscreen_login=use_fullscreen,
        auto_select_computer=auto_select_computer,
    )
    return runner.run()


if __name__ == "__main__":
    sys.exit(run_client_with_backend())
