"""
Unit Tests cho ChatController
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.controllers.chat_controller import ChatController


def test_chat_controller_init():
    """Test khởi tạo ChatController"""
    print("\n" + "=" * 50)
    print("TEST: ChatController Initialization")
    print("=" * 50)
    
    controller = ChatController()
    
    assert controller is not None
    assert controller._chat_history is not None
    assert controller._current_computer is None
    
    print("✓ ChatController initialized successfully")
    return True


def test_select_computer():
    """Test chọn máy để chat"""
    print("\n" + "=" * 50)
    print("TEST: Select Computer")
    print("=" * 50)
    
    controller = ChatController()
    controller.select_computer("PC-01")
    
    assert controller.get_current_computer() == "PC-01"
    print("✓ Computer selected successfully")
    return True


def test_send_message_no_computer():
    """Test gửi tin nhắn khi chưa chọn máy"""
    print("\n" + "=" * 50)
    print("TEST: Send Message (No Computer)")
    print("=" * 50)
    
    controller = ChatController()
    
    result = controller.send_message("", "Hello")
    assert result == False
    
    print("✓ Cannot send message without selecting computer")
    return True


def test_send_message_empty_content():
    """Test gửi tin nhắn với nội dung rỗng"""
    print("\n" + "=" * 50)
    print("TEST: Send Message (Empty Content)")
    print("=" * 50)
    
    controller = ChatController()
    
    result = controller.send_message("PC-01", "")
    assert result == False
    
    print("✓ Cannot send empty message")
    return True


def test_send_message_success():
    """Test gửi tin nhắn thành công"""
    print("\n" + "=" * 50)
    print("TEST: Send Message Success")
    print("=" * 50)
    
    controller = ChatController()
    controller.select_computer("PC-01")
    
    result = controller.send_message("PC-01", "Xin chào!")
    assert result == True
    
    messages = controller.get_messages("PC-01")
    assert len(messages) >= 1
    found = False
    for m in messages:
        if m.get('msg') == "Xin chào!" and m.get('from') == "admin":
            found = True
            break
    assert found, "Message not found in history"
    
    print("✓ Message sent and saved successfully")
    return True


def test_receive_message():
    """Test nhận tin nhắn từ client"""
    print("\n" + "=" * 50)
    print("TEST: Receive Message")
    print("=" * 50)
    
    controller = ChatController()
    
    result = controller.receive_message("PC-01", "Cần hỗ trợ")
    assert result == True
    
    messages = controller.get_messages("PC-01")
    found = False
    for m in messages:
        if m.get('msg') == "Cần hỗ trợ" and m.get('from') == "client":
            found = True
            break
    assert found, "Received message not found"
    
    print("✓ Message received and saved successfully")
    return True


def test_get_all_messages():
    """Test lấy tất cả tin nhắn"""
    print("\n" + "=" * 50)
    print("TEST: Get All Messages")
    print("=" * 50)
    
    controller = ChatController()
    computer_name = "PC-TEST-ALL"
    
    controller.send_message(computer_name, "Tin nhắn 1")
    controller.receive_message(computer_name + "B", "Tin nhắn 2")
    
    all_messages = controller.get_all_messages()
    assert isinstance(all_messages, list)
    
    print(f"✓ Found {len(all_messages)} messages")
    return True


def test_get_online_computers():
    """Test lấy danh sách máy online"""
    print("\n" + "=" * 50)
    print("TEST: Get Online Computers")
    print("=" * 50)
    
    controller = ChatController()
    
    computers = controller.get_online_computers()
    assert isinstance(computers, list)
    
    print(f"✓ Online computers: {computers}")
    return True


def test_get_recent_conversations():
    """Test lấy các cuộc trò chuyện gần đây"""
    print("\n" + "=" * 50)
    print("TEST: Get Recent Conversations")
    print("=" * 50)
    
    controller = ChatController()
    pc1 = "PC-TEST-RECENT1"
    pc2 = "PC-TEST-RECENT2"
    
    controller.send_message(pc1, "Tin nhắn mới")
    controller.receive_message(pc2, "Phản hồi")
    
    conversations = controller.get_recent_conversations(limit=10)
    assert isinstance(conversations, list)
    
    print(f"✓ Found {len(conversations)} recent conversations")
    for conv in conversations:
        print(f"   - {conv.get('computer')}: {conv.get('last_message')}")
    
    return True


def test_mark_as_read():
    """Test đánh dấu đã đọc"""
    print("\n" + "=" * 50)
    print("TEST: Mark as Read")
    print("=" * 50)
    
    controller = ChatController()
    pc = "PC-TEST-READ"
    
    controller.receive_message(pc, "Tin nhắn mới")
    
    unread_before = controller.get_computer_unread_count(pc)
    print(f"Unread before: {unread_before}")
    
    controller.mark_as_read(pc)
    
    unread_after = controller.get_computer_unread_count(pc)
    print(f"Unread after: {unread_after}")
    
    assert unread_after == 0
    print("✓ Messages marked as read")
    return True


def test_clear_history():
    """Test xóa lịch sử chat"""
    print("\n" + "=" * 50)
    print("TEST: Clear History")
    print("=" * 50)
    
    controller = ChatController()
    pc1 = "PC-TEST-CLEAR1"
    pc2 = "PC-TEST-CLEAR2"
    
    controller.send_message(pc1, "Test 1")
    controller.send_message(pc2, "Test 2")
    
    controller.clear_history(pc1)
    messages_pc01 = controller.get_messages(pc1)
    messages_pc02 = controller.get_messages(pc2)
    
    assert len(messages_pc01) == 0
    assert len(messages_pc02) >= 1
    
    print("✓ Clear history by computer works")
    
    controller.clear_history()
    all_messages = controller.get_all_messages()
    assert len(all_messages) == 0
    
    print("✓ Clear all history works")
    return True


def test_message_format():
    """Test định dạng tin nhắn"""
    print("\n" + "=" * 50)
    print("TEST: Message Format")
    print("=" * 50)
    
    controller = ChatController()
    pc = "PC-TEST-FORMAT"
    controller.send_message(pc, "Test message")
    
    messages = controller.get_messages(pc)
    assert len(messages) >= 1
    
    msg = messages[-1]
    
    assert 'from' in msg
    assert 'msg' in msg
    assert 'time' in msg
    assert 'timestamp' in msg
    
    assert ':' in msg['time']
    
    print("✓ Message format is correct")
    return True


def run_all_chat_tests():
    """Run all ChatController tests"""
    print("\n" + "=" * 60)
    print("CHAT CONTROLLER UNIT TESTS")
    print("=" * 60)
    
    tests = [
        test_chat_controller_init,
        test_select_computer,
        test_send_message_no_computer,
        test_send_message_empty_content,
        test_send_message_success,
        test_receive_message,
        test_get_all_messages,
        test_get_online_computers,
        test_get_recent_conversations,
        test_mark_as_read,
        test_clear_history,
        test_message_format,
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
    run_all_chat_tests()
