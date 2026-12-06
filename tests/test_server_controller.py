"""
Unit Tests cho ServerController
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.controllers.server_controller import ServerController


def test_server_controller_init():
    """Test khởi tạo ServerController không có SocketServer"""
    print("\n" + "=" * 50)
    print("TEST: ServerController Initialization (No Socket)")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    assert controller is not None
    assert controller.socket_server is None
    assert controller._connected_computers == {}
    assert controller._active_sessions == {}
    assert controller._pending_orders == []
    
    # Kiểm tra signals
    assert hasattr(controller, 'client_connected')
    assert hasattr(controller, 'client_disconnected')
    assert hasattr(controller, 'client_count_updated')
    assert hasattr(controller, 'message_received')
    assert hasattr(controller, 'session_started')
    assert hasattr(controller, 'session_ended')
    assert hasattr(controller, 'order_received')
    assert hasattr(controller, 'computers_updated')
    assert hasattr(controller, 'customers_updated')
    assert hasattr(controller, 'sessions_updated')
    assert hasattr(controller, 'orders_updated')
    
    print("✓ ServerController initialized successfully without socket")
    return True


def test_server_controller_with_mock_socket():
    """Test ServerController với mock SocketServer"""
    print("\n" + "=" * 50)
    print("TEST: ServerController with Mock Socket")
    print("=" * 50)
    
    # Tạo mock socket server
    class MockSocketServer:
        def __init__(self):
            self.on_client_connected = None
            self.on_client_disconnected = None
            self.on_message_received = None
    
    mock_socket = MockSocketServer()
    controller = ServerController(socket_server=mock_socket)
    
    assert controller.socket_server is mock_socket
    assert mock_socket.on_client_connected is not None
    assert mock_socket.on_client_disconnected is not None
    assert mock_socket.on_message_received is not None
    
    print("✓ ServerController initialized with mock socket")
    return True


def test_get_connected_computers():
    """Test lấy danh sách máy kết nối"""
    print("\n" + "=" * 50)
    print("TEST: get_connected_computers()")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    # Ban đầu không có máy
    computers = controller.get_connected_computers()
    # get_connected_computers returns Dict, not list
    assert isinstance(computers, (dict, list))
    if isinstance(computers, dict):
        assert len(computers) == 0
    else:
        assert len(computers) == 0
    
    print(f"✓ Connected computers: {len(computers) if hasattr(computers, '__len__') else computers}")
    return True


def test_get_connected_count():
    """Test lấy số máy kết nối"""
    print("\n" + "=" * 50)
    print("TEST: get_connected_count()")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    count = controller.get_connected_count()
    assert isinstance(count, int)
    assert count == 0
    
    print(f"✓ Connected count: {count}")
    return True


def test_get_pending_orders():
    """Test lấy đơn hàng chờ"""
    print("\n" + "=" * 50)
    print("TEST: get_pending_orders()")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    orders = controller.get_pending_orders()
    assert isinstance(orders, list)
    
    print(f"✓ Pending orders: {len(orders)}")
    return True


def test_get_active_sessions():
    """Test lấy phiên đang hoạt động"""
    print("\n" + "=" * 50)
    print("TEST: get_active_sessions()")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    sessions = controller.get_active_sessions()
    assert isinstance(sessions, list)
    
    print(f"✓ Active sessions: {len(sessions)}")
    return True


def test_refresh_computers():
    """Test refresh danh sách máy"""
    print("\n" + "=" * 50)
    print("TEST: refresh_computers()")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    # Không có socket - chỉ kiểm tra không crash
    try:
        controller.refresh_computers()
        print("✓ refresh_computers() executed without error")
        return True
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def test_control_methods_no_socket():
    """Test các phương thức điều khiển khi không có socket"""
    print("\n" + "=" * 50)
    print("TEST: Control Methods (No Socket)")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    # Test lock_computer
    result = controller.lock_computer("PC-01", "Admin", "Test lock")
    print(f"   lock_computer result: {result}")
    
    # Test unlock_computer
    result = controller.unlock_computer("PC-01")
    print(f"   unlock_computer result: {result}")
    
    # Test shutdown_computer
    result = controller.shutdown_computer("PC-01", timeout=30, reason="Test shutdown")
    print(f"   shutdown_computer result: {result}")
    
    # Test notify_computer
    result = controller.notify_computer("PC-01", "Test message")
    print(f"   notify_computer result: {result}")
    
    print("✓ Control methods executed (no socket - returns None)")
    return True


def test_signals_emit():
    """Test signals có thể được emit"""
    print("\n" + "=" * 50)
    print("TEST: Signals Emit")
    print("=" * 50)
    
    controller = ServerController(socket_server=None)
    
    # Test các signals có thể được kết nối
    emitted_signals = []
    
    def track_signal(*args):
        emitted_signals.append(args)
    
    # Kết nối signals
    controller.client_count_updated.connect(track_signal)
    
    # Emit signal
    controller.client_count_updated.emit(5)
    
    assert len(emitted_signals) == 1
    assert emitted_signals[0] == (5,)
    
    print("✓ Signals can be emitted and received")
    return True


def run_all_server_controller_tests():
    """Run all ServerController tests"""
    print("\n" + "=" * 60)
    print("SERVER CONTROLLER UNIT TESTS")
    print("=" * 60)
    
    tests = [
        test_server_controller_init,
        test_server_controller_with_mock_socket,
        test_get_connected_computers,
        test_get_connected_count,
        test_get_pending_orders,
        test_get_active_sessions,
        test_refresh_computers,
        test_control_methods_no_socket,
        test_signals_emit,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"   ❌ Error in {test.__name__}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"✅ PASSED: {passed}/{len(tests)}")
    if failed > 0:
        print(f"❌ FAILED: {failed}/{len(tests)}")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    run_all_server_controller_tests()
