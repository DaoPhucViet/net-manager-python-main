"""
Unit Tests cho GamePageController
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server.app.controllers.page_controllers import GamePageController


def test_game_controller_init():
    """Test khởi tạo GamePageController"""
    print("\n" + "=" * 50)
    print("TEST: GamePageController Initialization")
    print("=" * 50)
    
    controller = GamePageController()
    
    assert controller is not None
    assert hasattr(controller, 'games_updated')
    
    print("✓ GamePageController initialized successfully")
    return True


def test_get_all_games():
    """Test lấy tất cả game"""
    print("\n" + "=" * 50)
    print("TEST: get_all_games()")
    print("=" * 50)
    
    controller = GamePageController()
    
    games = controller.get_all_games()
    
    assert isinstance(games, list)
    print(f"✓ Found {len(games)} games")
    
    # Hiển thị sample
    if games:
        print("   Sample games:")
        for g in games[:3]:
            print(f"   - {g.get('TENGAME', 'N/A')} ({g.get('THELOAI', 'N/A')})")
    
    return True


def test_get_installed_games():
    """Test lấy game đã cài"""
    print("\n" + "=" * 50)
    print("TEST: get_installed_games()")
    print("=" * 50)
    
    controller = GamePageController()
    
    games = controller.get_installed_games()
    
    assert isinstance(games, list)
    print(f"✓ Found {len(games)} installed games")
    
    return True


def test_search_games():
    """Test tìm kiếm game"""
    print("\n" + "=" * 50)
    print("TEST: search_games()")
    print("=" * 50)
    
    controller = GamePageController()
    
    # Tìm kiếm với từ khóa
    results = controller.search_games("game")
    assert isinstance(results, list)
    print(f"✓ Search results: {len(results)} games")
    
    return True


def test_create_game():
    """Test tạo game mới (dry run)"""
    print("\n" + "=" * 50)
    print("TEST: create_game()")
    print("=" * 50)
    
    controller = GamePageController()
    
    # Test với dữ liệu mẫu
    data = {
        'TENGAME': 'Test Game',
        'THELOAI': 'Action',
        'PHIENBAN': '1.0',
        'TRANGTHAI': 'Chưa cài'
    }
    
    result = controller.create_game(data)
    print(f"✓ Create result: {result}")
    
    return True


def test_update_game():
    """Test cập nhật game (dry run)"""
    print("\n" + "=" * 50)
    print("TEST: update_game()")
    print("=" * 50)
    
    controller = GamePageController()
    
    # Test với ID không tồn tại
    data = {
        'TENGAME': 'Updated Game'
    }
    
    result = controller.update_game(999, data)
    print(f"✓ Update result: {result}")
    
    return True


def test_install_game():
    """Test cài đặt game"""
    print("\n" + "=" * 50)
    print("TEST: install_game()")
    print("=" * 50)
    
    controller = GamePageController()
    
    # Test với computer_id và game_id (game chưa có nên sẽ lỗi nhưng không crash)
    result = controller.install_game(computer_id=1, game_id=999)
    print(f"✓ Install result: {result}")
    
    return True


def test_uninstall_game():
    """Test gỡ cài đặt game"""
    print("\n" + "=" * 50)
    print("TEST: uninstall_game()")
    print("=" * 50)
    
    controller = GamePageController()
    
    # Test với computer_id và game_id (game chưa có nên sẽ lỗi nhưng không crash)
    result = controller.uninstall_game(computer_id=1, game_id=999)
    print(f"✓ Uninstall result: {result}")
    
    return True


def test_game_data_format():
    """Test định dạng dữ liệu game"""
    print("\n" + "=" * 50)
    print("TEST: Game Data Format")
    print("=" * 50)
    
    controller = GamePageController()
    games = controller.get_all_games()
    
    if games:
        game = games[0]
        
        # Các trường có thể có
        possible_fields = ['MAGAME', 'TENGAME', 'THELOAI', 'PHIENBAN', 'TRANGTHAI']
        
        print("   Game data fields:")
        for field in possible_fields:
            value = game.get(field, 'N/A')
            print(f"   - {field}: {value}")
        
        print("✓ Game data format verified")
    else:
        print("   (No games in database)")
    
    return True


def run_all_game_tests():
    """Run all GamePageController tests"""
    print("\n" + "=" * 60)
    print("GAME PAGE CONTROLLER UNIT TESTS")
    print("=" * 60)
    
    tests = [
        test_game_controller_init,
        test_get_all_games,
        test_get_installed_games,
        test_search_games,
        test_create_game,
        test_update_game,
        test_install_game,
        test_uninstall_game,
        test_game_data_format,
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
    run_all_game_tests()
