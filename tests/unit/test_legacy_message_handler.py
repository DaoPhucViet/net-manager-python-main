from types import SimpleNamespace

from server.app.socket.message_handler import MessageHandler


class FakeSessionRepo:
    def __init__(self):
        self.active = {"MAPHIEN": 88, "MAKHACHHANG": 10}

    def get_active_session_by_computer(self, computer_id):
        assert computer_id == 2
        return dict(self.active)


class FakeSessionService:
    def __init__(self):
        self.session_repo = FakeSessionRepo()
        self.ended = []

    def end_session(self, session_id, payment_method="TIỀN MẶT"):
        self.ended.append((session_id, payment_method))
        return {
            "status": "success",
            "data": {"session_id": session_id, "total_cost": 1000},
            "message": "ok",
        }


class FakeOrderService:
    def __init__(self):
        self.created = []

    def create_order(self, customer_id, session_id, items):
        self.created.append({
            "customer_id": customer_id,
            "session_id": session_id,
            "items": items,
        })
        return {
            "status": "success",
            "data": {"order_id": 5, "total": 30000},
        }

    def get_menu(self):
        return {
            "status": "success",
            "data": [{"MADICHVU": 7, "TENDICHVU": "Nuoc suoi"}],
        }


def make_handler():
    handler = MessageHandler(server=SimpleNamespace(clients_lock=None, clients={}))
    handler._session_service = FakeSessionService()
    handler._service_order_service = FakeOrderService()
    client = SimpleNamespace(computer_id=2)
    return handler, client


def test_logout_falls_back_to_active_session_by_computer():
    handler, client = make_handler()

    response = handler._handle_logout(client, "MAY-02", {"type": "logout"})

    assert response["type"] == "logout_response"
    assert response["status"] == "success"
    assert handler.session_service.ended == [(88, "TIỀN MẶT")]


def test_order_normalizes_items_and_uses_active_session_when_missing():
    handler, client = make_handler()

    response = handler._handle_order_service(
        client,
        "MAY-02",
        {"type": "order_service", "items": [{"service_id": "7", "quantity": "3"}]},
    )

    assert response["type"] == "order_confirmed"
    assert handler.service_order_service.created == [{
        "customer_id": 10,
        "session_id": 88,
        "items": [{"madichvu": 7, "soluong": 3}],
    }]


def test_get_menu_uses_service_order_service():
    handler, client = make_handler()

    response = handler._handle_get_menu(client, "MAY-02", {"type": "get_menu"})

    assert response["type"] == "menu_data"
    assert response["status"] == "success"
    assert response["data"][0]["MADICHVU"] == 7

