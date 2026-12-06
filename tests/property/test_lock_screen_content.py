"""Property test for the :class:`LockScreenView` required content.

Covers task 10.7 of the game-cafe-system-revamp spec.

**Property 37: Lock screen renders required content**

For any :class:`ClientState` (any combination of ``tenmay`` and
``connection_status``), the rendered widget tree of
:class:`client.app.views.lock_screen.LockScreenView` always contains:

1. a logo placeholder label,
2. a machine-name label that shows the resolved ``tenmay`` or the
   ``"Pending..."`` placeholder when the server has not yet pushed a
   ``connected_ack``,
3. a connection-status label whose text reflects ``connection_status``,
4. **exactly one** button labelled ``"Đăng nhập"`` — the single login
   entry point mandated by Requirement 2.3.

PyQt5 is required to instantiate the widget; the whole module is skipped
when PyQt5 is not available so the property suite still runs in headless
environments without the Qt runtime.

**Validates: Requirements 2.3**
"""
from __future__ import annotations

import os
import sys
from typing import Optional

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

# Skip the entire module on environments without PyQt5 — the widget cannot
# be instantiated otherwise and the property is undefined.
pytest.importorskip("PyQt5")

# Headless Qt platform for CI. Set before any QApplication is instantiated.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtWidgets  # noqa: E402  -- imported after importorskip.

from client.app.models.client_state import (  # noqa: E402
    CONNECTION_CONNECTED,
    CONNECTION_CONNECTING,
    CONNECTION_DISCONNECTED,
    CONNECTION_ERROR,
    ClientState,
)
from client.app.views.lock_screen import LockScreenView  # noqa: E402


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# QApplication fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every property test below.

    Qt requires exactly one ``QApplication`` per process, so we reuse the
    instance created by an earlier test module when available.  We never
    call ``app.quit()`` on teardown because pytest may run additional Qt
    suites that share this instance.
    """
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# Connection status drawn from the four documented values defined in
# ``client.app.models.client_state``.  The set is closed; sampling from it
# keeps the generator focused on values the lock screen will ever render.
_CONNECTION_STATUS_STRATEGY = st.sampled_from(
    (
        CONNECTION_DISCONNECTED,
        CONNECTION_CONNECTING,
        CONNECTION_CONNECTED,
        CONNECTION_ERROR,
    )
)


def _printable_text(min_size: int, max_size: int) -> st.SearchStrategy[str]:
    """Generate text without control characters or surrogates.

    ``QLabel.setText`` may transform or reject control characters, which
    would obscure the property under test.
    """
    return st.text(
        alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
        min_size=min_size,
        max_size=max_size,
    )


# ``tenmay`` may be ``None`` (server has not yet resolved the machine) or a
# non-blank string mirroring a ``MAYTRAM.TENMAY`` value.
_TENMAY_STRATEGY = st.one_of(
    st.none(),
    _printable_text(min_size=1, max_size=20).filter(lambda s: s.strip() != ""),
)


# ---------------------------------------------------------------------------
# Property 37
# ---------------------------------------------------------------------------


_LOGIN_BUTTON_LABEL = "Đăng nhập"
_LOGO_PLACEHOLDER = "Cafe Logo"
_MACHINE_PENDING_PLACEHOLDER = "Pending..."


@settings(
    max_examples=60,
    # Building Qt widgets is slower than a pure-Python call, so relax the
    # default per-example deadline.  Reusing one ``QApplication`` across
    # examples is intentional, hence the function-scoped fixture warning
    # is suppressed.
    deadline=None,
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
@given(
    tenmay=_TENMAY_STRATEGY,
    connection_status=_CONNECTION_STATUS_STRATEGY,
)
def test_lock_screen_always_renders_required_content(
    qapp,
    tenmay: Optional[str],
    connection_status: str,
) -> None:
    """The lock screen must always expose its four mandated widgets.

    For any ``(tenmay, connection_status)`` pair the widget tree must
    contain:

    * a logo placeholder label,
    * a machine-name label that shows ``tenmay`` or the ``"Pending..."``
      placeholder when ``tenmay`` is ``None``,
    * a connection-status label that is non-empty and reflects the
      ``connection_status`` constant,
    * **exactly one** ``QPushButton`` whose visible label is ``"Đăng nhập"``.
    """
    state = ClientState()
    state.apply_connection_change(connection_status)
    if tenmay is not None:
        state.apply_connected_ack(
            {"mamay": 1, "tenmay": tenmay, "pending": False}
        )

    view = LockScreenView(state)
    try:
        # 1. Logo placeholder is rendered.
        assert view.logo_label is not None
        assert _LOGO_PLACEHOLDER in view.logo_label.text(), (
            f"logo placeholder missing: got {view.logo_label.text()!r}"
        )

        # 2. Machine-name label is present and shows the resolved name or
        #    the ``Pending...`` placeholder.
        assert view.machine_label is not None
        machine_text = view.machine_label.text()
        if tenmay is None:
            assert machine_text == _MACHINE_PENDING_PLACEHOLDER, (
                f"expected pending placeholder, got {machine_text!r}"
            )
        else:
            assert machine_text == tenmay, (
                f"machine label mismatch: tenmay={tenmay!r} "
                f"but label shows {machine_text!r}"
            )

        # 3. Connection-status label is present and non-empty for every
        #    documented status constant.
        assert view.status_label is not None
        status_text = view.status_label.text()
        assert status_text != "", (
            f"status label empty for connection_status={connection_status!r}"
        )

        # 4. Exactly one button labelled ``Đăng nhập`` exists in the
        #    widget tree (Requirement 2.3 mandates a *single* login entry
        #    point).
        login_buttons = [
            btn
            for btn in view.findChildren(QtWidgets.QPushButton)
            if btn.text() == _LOGIN_BUTTON_LABEL
        ]
        assert len(login_buttons) == 1, (
            f"expected exactly one '{_LOGIN_BUTTON_LABEL}' button, "
            f"found {len(login_buttons)}"
        )
        # The button held by the public attribute matches the one found
        # in the widget tree, guarding against accidental duplication.
        assert login_buttons[0] is view.login_button
    finally:
        # Detach from any parent and let Qt reclaim the widget so the
        # offscreen platform does not accumulate frames across examples.
        view.setParent(None)
        view.deleteLater()
