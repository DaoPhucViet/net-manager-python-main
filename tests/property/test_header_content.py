"""Property test for the dashboard ``HeaderWidget`` content.

Covers task 12.3 of the game-cafe-system-revamp spec.

**Property 42: Header content**

For any ``(operator_name, server_time, db_status, rt_status)``, the
rendered top header (``HeaderWidget``) contains the operator name, the
formatted server time and one indicator each for ``Database`` and
``Realtime_Channel`` connectivity.

**Validates: Requirements 1.6**
"""
from __future__ import annotations

from datetime import datetime

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

# Skip the entire module when PyQt5 is not available so this property test
# does not break headless CI environments without the Qt runtime.
pytest.importorskip("PyQt5", reason="PyQt5 not installed; header property test skipped.")

from PyQt5.QtWidgets import QApplication  # noqa: E402  (after importorskip)

from server.app.views.main_window import (  # noqa: E402  (after importorskip)
    CONNECTIVITY_STATES,
    HeaderWidget,
)


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Qt application — created once for the whole module so Hypothesis examples
# can re-use a single ``HeaderWidget`` instance without leaking widgets.
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture(scope="module")
def header(qapp):
    widget = HeaderWidget()
    try:
        yield widget
    finally:
        widget.deleteLater()
        qapp.processEvents()


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# Operator names use a printable text strategy; ``None`` is also legal per the
# slot contract (``set_operator_name`` coerces ``None`` to an empty string).
_OPERATOR_NAME = st.one_of(
    st.none(),
    st.text(
        alphabet=st.characters(
            min_codepoint=0x20,
            max_codepoint=0x7E,
            blacklist_categories=("Cs",),
        ),
        min_size=0,
        max_size=64,
    ),
)

# Server time is any naive datetime in a wide but realistic range.
_SERVER_TIME = st.datetimes(
    min_value=datetime(2000, 1, 1),
    max_value=datetime(2099, 12, 31, 23, 59, 59),
)

# Connectivity status is drawn from the four documented states.
_CONNECTIVITY_STATUS = st.sampled_from(sorted(CONNECTIVITY_STATES))


# ---------------------------------------------------------------------------
# Property 42
# ---------------------------------------------------------------------------


@settings(
    max_examples=80,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    operator_name=_OPERATOR_NAME,
    server_time=_SERVER_TIME,
    db_status=_CONNECTIVITY_STATUS,
    rt_status=_CONNECTIVITY_STATUS,
)
def test_header_renders_all_four_fields(
    header: HeaderWidget,
    operator_name,
    server_time: datetime,
    db_status: str,
    rt_status: str,
) -> None:
    """Property 42: the header always renders the four mandated fields.

    The header is asked to display an arbitrary ``(operator_name,
    server_time, db_status, rt_status)`` tuple via its public slots, and the
    four labels (operator, server time, Database dot, Realtime_Channel dot)
    must reflect the requested values.
    """
    header.set_operator_name(operator_name)
    header.set_server_time(server_time)
    header.set_database_status(db_status)
    header.set_realtime_status(rt_status)

    # 1. Operator name label is present and shows the requested string.
    expected_operator = "" if operator_name is None else str(operator_name)
    assert header.operator_label is not None
    assert header.operator_label.text() == expected_operator

    # 2. Server-time label is present and shows the formatted timestamp.
    expected_time_text = server_time.strftime("%Y-%m-%d %H:%M:%S")
    assert header.server_time_label is not None
    assert header.server_time_label.text() == expected_time_text

    # 3. Database connectivity indicator is present and reflects the state.
    assert header.database_dot is not None
    assert header.database_status == db_status
    assert header.database_dot.property("state") == db_status
    # The dot is rendered with a non-empty glyph so the indicator is visible.
    assert header.database_dot.text() != ""

    # 4. Realtime_Channel connectivity indicator is present and reflects the state.
    assert header.realtime_dot is not None
    assert header.realtime_status == rt_status
    assert header.realtime_dot.property("state") == rt_status
    assert header.realtime_dot.text() != ""
