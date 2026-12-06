from client.app.controllers.legacy_tcp_controller import LegacyClientController


class Signal:
    def __init__(self):
        self.handlers = []

    def connect(self, handler):
        self.handlers.append(handler)

    def emit(self, *args):
        for handler in list(self.handlers):
            handler(*args)


class FakeSocket:
    def __init__(self):
        self.message_received = Signal()
        self.registered = Signal()
        self.connected_flag = True
        self.computer_id = 2
        self.computer_name = "MAY-02"
        self.sent = []

    def connect_to_server(self):
        self.connected_flag = True
        return True

    def disconnect(self):
        self.connected_flag = False

    def set_computer_info(self, computer_id, computer_name):
        self.computer_id = computer_id
        self.computer_name = computer_name

    def send_message(self, message):
        self.sent.append(message)
        return True


def make_controller():
    fake = FakeSocket()
    controller = LegacyClientController(
        computer_id=2,
        computer_name="MAY-02",
        server_host="127.0.0.1",
        server_port=9999,
        socket_client=fake,
    )
    return controller, fake


def test_login_response_stores_customer_and_session():
    controller, fake = make_controller()
    seen = []
    controller.login_success.connect(seen.append)

    fake.message_received.emit({
        "type": "login_response",
        "status": "success",
        "data": {
            "customer_id": 10,
            "customer_name": "Nguyen Van A",
            "balance": 50000,
            "session_id": 99,
            "computer_id": 2,
            "computer_name": "MAY-02",
        },
    })

    assert controller.customer_id == 10
    assert controller.customer_name == "Nguyen Van A"
    assert controller.session_id == 99
    assert controller.state.session_id == 99
    assert seen and seen[0]["customer_id"] == 10


def test_logout_sends_session_payload_and_clears_on_success():
    controller, fake = make_controller()
    controller.customer_id = 10
    controller.session_id = 99
    seen = []
    controller.logout_success.connect(lambda: seen.append(True))

    assert controller.logout() is True
    assert fake.sent[-1]["type"] == "logout"
    assert fake.sent[-1]["customer_id"] == 10
    assert fake.sent[-1]["session_id"] == 99

    fake.message_received.emit({"type": "logout_response", "status": "success"})

    assert controller.customer_id is None
    assert controller.session_id is None
    assert seen == [True]


def test_order_and_support_payloads_are_canonical():
    controller, fake = make_controller()
    controller.customer_id = 10
    controller.session_id = 99

    assert controller.order_service([{"service_id": "7", "quantity": "2"}]) is True
    assert fake.sent[-1]["type"] == "order_service"
    assert fake.sent[-1]["items"] == [{"madichvu": 7, "soluong": 2}]

    assert controller.send_chat_message("Can ho tro", category="support") is True
    assert fake.sent[-1]["type"] == "client_message"
    assert fake.sent[-1]["category"] == "support"
    assert fake.sent[-1]["message"] == "Can ho tro"


def test_change_password_sends_logged_in_customer_and_waits_for_response():
    controller, fake = make_controller()
    controller.customer_id = 10
    success = []
    failed = []
    controller.change_password_success.connect(success.append)
    controller.change_password_failed.connect(failed.append)

    assert controller.change_password("old-pass", "new-pass") is True
    assert fake.sent[-1]["type"] == "change_password"
    assert fake.sent[-1]["customer_id"] == 10
    assert fake.sent[-1]["old_password"] == "old-pass"
    assert fake.sent[-1]["new_password"] == "new-pass"

    fake.message_received.emit({
        "type": "change_password_success",
        "status": "success",
        "message": "ok",
    })

    assert success == ["ok"]
    assert failed == []


def test_change_password_rejects_missing_customer_locally():
    controller, fake = make_controller()
    failed = []
    controller.change_password_failed.connect(failed.append)

    assert controller.change_password("old-pass", "new-pass") is False
    assert fake.sent == []
    assert failed


def test_control_commands_emit_ui_signals():
    controller, fake = make_controller()
    locks = []
    shutdowns = []
    controller.lock_screen_requested.connect(lambda reason, message: locks.append((reason, message)))
    controller.shutdown_requested.connect(lambda timeout, reason: shutdowns.append((timeout, reason)))

    fake.message_received.emit({
        "type": "lock",
        "reason": "operator",
        "message": "locked",
    })
    fake.message_received.emit({
        "type": "shutdown",
        "timeout": 5,
        "reason": "operator",
    })

    assert locks == [("operator", "locked")]
    assert shutdowns == [(5, "operator")]
