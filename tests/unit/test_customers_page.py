"""Unit tests for ``server.app.views.customers_page``.

Two layers of coverage:

1. **Pure helper tests** for :func:`search` — these run without Qt so they
   execute in any environment.
2. **Widget smoke tests** for :class:`CustomersPage` — guarded by
   ``pytest.importorskip("PyQt5")`` and require a Qt platform plugin
   (``offscreen`` is sufficient on CI).

The module is loaded by file path to bypass ``server/app/views/__init__.py``
which currently imports legacy modules with heavier dependencies. The same
loading trick is used by ``tests/unit/test_machine_card.py``.

Validates: Requirements 3.2, 3.7
"""
from __future__ import annotations

import importlib.util
import os
import sys
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Optional

import pytest

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Module loading helper
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "customers_page.py"
)


def _load_customers_page_module():
    """Load ``customers_page`` by file path, bypassing the package init."""
    spec = importlib.util.spec_from_file_location(
        "customers_page_under_test", _MODULE_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


customers_page = _load_customers_page_module()
search = customers_page.search


# ---------------------------------------------------------------------------
# Fixture data — a lightweight dataclass mirroring ``Khachhang``.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FakeCustomer:
    """Slim dataclass mirroring the public surface ``search`` reads."""

    makhachhang: int
    hoten: str
    sodienthoai: Optional[str]
    sodu: Decimal = Decimal("0")
    loaikhach: str = "THƯỜNG"
    trangthai: str = "HOẠT ĐỘNG"


SAMPLE_CUSTOMERS = [
    FakeCustomer(1, "Nguyễn Văn A", "0901234567"),
    FakeCustomer(2, "Trần Thị B", "0912345678"),
    FakeCustomer(3, "Lê Văn C", None),
    FakeCustomer(4, "Phạm Thị Dung", "0987654321"),
    FakeCustomer(5, "alice nguyen", "+84-901-000-111"),
]


# ===========================================================================
# Pure helper tests — no Qt required.
# ===========================================================================


class TestSearchHelper:
    """Validate the documented contract of :func:`search` (Req 3.2)."""

    def test_empty_query_returns_every_record(self) -> None:
        assert search(SAMPLE_CUSTOMERS, "") == list(SAMPLE_CUSTOMERS)

    def test_whitespace_only_query_returns_every_record(self) -> None:
        assert search(SAMPLE_CUSTOMERS, "   \t\n  ") == list(SAMPLE_CUSTOMERS)

    def test_returns_a_fresh_list_for_empty_query(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "")
        # Must not return the input by reference — caller may mutate.
        assert result is not SAMPLE_CUSTOMERS

    def test_substring_match_on_hoten_is_case_insensitive(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "nguyen")
        # Matches "Nguyễn Văn A" (no — not without diacritics) and
        # "alice nguyen" — the helper does NOT do diacritic folding so only
        # the diacritic-free row matches.
        assert SAMPLE_CUSTOMERS[4] in result
        assert all(
            "nguyen" in (c.hoten or "").lower()
            or "nguyen" in (c.sodienthoai or "").lower()
            for c in result
        )

    def test_substring_match_on_hoten_with_diacritics(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "Nguyễn")
        assert result == [SAMPLE_CUSTOMERS[0]]

    def test_substring_match_on_sodienthoai(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "0912345")
        assert result == [SAMPLE_CUSTOMERS[1]]

    def test_partial_substring_in_phone(self) -> None:
        # "234" appears in two phone numbers (#1 and #2).
        result = search(SAMPLE_CUSTOMERS, "234")
        ids = {c.makhachhang for c in result}
        assert ids == {1, 2}

    def test_no_match_returns_empty_list(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "zzz-no-such-thing")
        assert result == []

    def test_query_is_case_insensitive(self) -> None:
        upper = search(SAMPLE_CUSTOMERS, "ALICE")
        lower = search(SAMPLE_CUSTOMERS, "alice")
        mixed = search(SAMPLE_CUSTOMERS, "Alice")
        assert upper == lower == mixed
        assert upper == [SAMPLE_CUSTOMERS[4]]

    def test_result_preserves_input_order(self) -> None:
        # "Văn" appears in rows #1 and #3; the result must keep that order.
        result = search(SAMPLE_CUSTOMERS, "Văn")
        assert [c.makhachhang for c in result] == [1, 3]

    def test_result_is_subset_of_input(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "0")
        assert all(c in SAMPLE_CUSTOMERS for c in result)

    def test_none_phone_does_not_break_matching(self) -> None:
        # Customer #3 has SODIENTHOAI=None; querying by his name must work.
        result = search(SAMPLE_CUSTOMERS, "Lê")
        assert result == [SAMPLE_CUSTOMERS[2]]

    def test_none_phone_excluded_from_phone_match(self) -> None:
        # Querying a phone substring must skip the row with None phone.
        result = search(SAMPLE_CUSTOMERS, "098")
        assert SAMPLE_CUSTOMERS[2] not in result

    def test_query_is_stripped(self) -> None:
        result = search(SAMPLE_CUSTOMERS, "  Trần  ")
        assert result == [SAMPLE_CUSTOMERS[1]]

    def test_empty_input_returns_empty_list(self) -> None:
        assert search([], "anything") == []

    def test_none_query_raises_typeerror(self) -> None:
        with pytest.raises(TypeError):
            search(SAMPLE_CUSTOMERS, None)  # type: ignore[arg-type]

    def test_works_with_mapping_input(self) -> None:
        rows = [
            {"hoten": "Nguyễn Văn A", "sodienthoai": "0901234567"},
            {"hoten": "Trần Thị B", "sodienthoai": "0912345678"},
        ]
        result = search(rows, "Trần")
        assert result == [rows[1]]


# ===========================================================================
# Widget smoke tests — guarded by PyQt5 availability.
# ===========================================================================

# Use the offscreen platform so widget tests can run on headless CI.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    """Provide a single ``QApplication`` for every smoke test in this module."""
    QtWidgets = pytest.importorskip("PyQt5.QtWidgets")
    app = QtWidgets.QApplication.instance()
    if app is None:
        app = QtWidgets.QApplication(sys.argv[:1])
    yield app


class TestCustomersPageWidget:
    """Smoke tests for :class:`CustomersPage` (Req 3.2, 3.7)."""

    def test_constructor_populates_table(self, qapp) -> None:
        page = customers_page.CustomersPage(SAMPLE_CUSTOMERS)
        assert page._table.rowCount() == len(SAMPLE_CUSTOMERS)
        assert page._table.columnCount() == len(customers_page.COLUMNS)
        # First column = MAKHACHHANG of first record.
        assert page._table.item(0, 0).text() == "1"
        assert page._table.item(0, 1).text() == "Nguyễn Văn A"

    def test_set_search_query_filters_table(self, qapp) -> None:
        page = customers_page.CustomersPage(SAMPLE_CUSTOMERS)
        page.set_search_query("Trần")
        assert page._table.rowCount() == 1
        assert page._table.item(0, 1).text() == "Trần Thị B"
        assert page.filtered_customers() == [SAMPLE_CUSTOMERS[1]]

    def test_set_customers_refreshes_with_active_filter(self, qapp) -> None:
        page = customers_page.CustomersPage([])
        page.set_search_query("alice")
        page.set_customers(SAMPLE_CUSTOMERS)
        assert page.filtered_customers() == [SAMPLE_CUSTOMERS[4]]
        assert page._table.rowCount() == 1

    def test_destructive_action_prompts_confirmation(self, qapp) -> None:
        page = customers_page.CustomersPage(SAMPLE_CUSTOMERS)
        prompts: list[tuple[str, str]] = []

        def confirm(title: str, body: str) -> bool:
            prompts.append((title, body))
            return False  # Operator declines.

        deleted: list = []
        page.set_confirm_hook(confirm)
        page.set_delete_callback(lambda c: deleted.append(c))

        page._table.selectRow(0)
        page._on_delete_clicked()

        # Exactly one confirmation was raised...
        assert len(prompts) == 1
        title, body = prompts[0]
        assert "xoá" in title.lower()
        # ...containing the affected record identifier (Req 3.7).
        assert "#1" in body
        assert "Nguyễn Văn A" in body
        # ...and the callback was NOT invoked because the operator declined.
        assert deleted == []

    def test_destructive_action_runs_callback_on_confirm(self, qapp) -> None:
        page = customers_page.CustomersPage(SAMPLE_CUSTOMERS)
        page.set_confirm_hook(lambda title, body: True)
        deleted: list = []
        page.set_delete_callback(lambda c: deleted.append(c))

        page._table.selectRow(2)
        page._on_delete_clicked()
        assert deleted == [SAMPLE_CUSTOMERS[2]]

    def test_lock_action_uses_lock_callback(self, qapp) -> None:
        page = customers_page.CustomersPage(SAMPLE_CUSTOMERS)
        page.set_confirm_hook(lambda title, body: True)
        locked: list = []
        page.set_lock_callback(lambda c: locked.append(c))

        page._table.selectRow(1)
        page._on_lock_clicked()
        assert locked == [SAMPLE_CUSTOMERS[1]]

    def test_no_selection_does_not_invoke_callback(self, qapp) -> None:
        page = customers_page.CustomersPage(SAMPLE_CUSTOMERS)
        prompts: list[tuple[str, str]] = []
        page.set_confirm_hook(lambda t, b: prompts.append((t, b)) or True)
        deleted: list = []
        page.set_delete_callback(lambda c: deleted.append(c))

        page._table.clearSelection()
        page._table.setCurrentCell(-1, -1)
        page._on_delete_clicked()
        # Callback never runs without a selected record.
        assert deleted == []
        # And the user is informed via the same hook.
        assert prompts and "chưa chọn" in prompts[0][0].lower()

    def test_balance_column_uses_currency_format(self, qapp) -> None:
        rows = [FakeCustomer(99, "Cao Bá Quát", "0900000000", Decimal("12345"))]
        page = customers_page.CustomersPage(rows)
        # Index of SODU column.
        sodu_col = next(
            i for i, (key, _) in enumerate(customers_page.COLUMNS) if key == "SODU"
        )
        assert "12,345" in page._table.item(0, sodu_col).text()
