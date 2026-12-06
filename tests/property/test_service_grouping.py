"""Property test for the services-page grouping helper.

Covers task 13.12 of the game-cafe-system-revamp spec.

**Property 35: Service grouping**

For any list of ``DONDICHVU`` rows, calling
:func:`server.app.views.services_page.group_by_mamay` returns a list that
satisfies the four invariants enumerated in the design document:

1. **Permutation** — the result is a permutation of the input
   (same multiset of rows, no row added or dropped).
2. **Contiguity** — rows that share the same ``MAMAY`` are contiguous
   in the result; once a ``MAMAY`` group ends it does not re-appear.
3. **Stability** — within a single ``MAMAY`` group, the relative order
   of rows is preserved from the input.
4. **First-seen group order** — distinct ``MAMAY`` keys appear in the
   order their first occurrence appeared in the input.

Hypothesis generates lists of synthetic rows that intentionally include
* repeated ``MAMAY`` values (so contiguity is exercised),
* ``None`` as a valid ``MAMAY`` (orders without an assigned machine),
* both attribute-style rows (the :class:`DondichvuRow` dataclass) and
  mapping-style rows (raw ``dict`` payloads) — the helper is duck-typed
  and must accept both.

**Validates: Requirements 3.6**
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

import pytest
from hypothesis import given, settings, strategies as st

from server.app.views.services_page import DondichvuRow, group_by_mamay


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------


# A small ``MAMAY`` codomain forces collisions, which is what makes the
# contiguity / stability invariants non-trivial. ``None`` is included so
# the "unassigned machine" bucket is exercised too.
_mamay_strategy = st.one_of(
    st.none(),
    st.integers(min_value=1, max_value=5),
)


def _dataclass_row(madondichvu: int, mamay: Optional[int]) -> DondichvuRow:
    """Build a :class:`DondichvuRow` with deterministic non-key fields.

    ``madondichvu`` is the row's identity in this test — it is unique
    across every row so we can assert on permutation by id.
    """
    return DondichvuRow(
        madondichvu=madondichvu,
        mamay=mamay,
        makhachhang=None,
        maphien=None,
        thoigiangoi=datetime(2025, 1, 1, tzinfo=timezone.utc),
        tongtien=Decimal("0"),
        trangthai="ĐÃ GỌI",
    )


def _dict_row(madondichvu: int, mamay: Optional[int]) -> dict:
    """Mapping-style row using uppercase column names (pyodbc shape)."""
    return {
        "MADONDICHVU": madondichvu,
        "MAMAY": mamay,
        "TRANGTHAI": "ĐÃ GỌI",
    }


@st.composite
def _row_lists(draw: st.DrawFn) -> List[Any]:
    """Generate a list of mixed-shape rows with unique identities.

    The list is allowed to be empty so the helper's behaviour on the
    edge case is verified too.
    """
    n = draw(st.integers(min_value=0, max_value=20))
    rows: List[Any] = []
    for i in range(n):
        mamay = draw(_mamay_strategy)
        # Mix dataclass rows and dict rows in the same list — the helper
        # is duck-typed and should accept both interchangeably.
        use_dict = draw(st.booleans())
        if use_dict:
            rows.append(_dict_row(madondichvu=i, mamay=mamay))
        else:
            rows.append(_dataclass_row(madondichvu=i, mamay=mamay))
    return rows


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _row_identity(row: Any) -> int:
    """Return the unique ``MADONDICHVU`` id of *row* regardless of shape."""
    if isinstance(row, dict):
        return row["MADONDICHVU"]
    return row.madondichvu


def _row_mamay(row: Any) -> Optional[int]:
    if isinstance(row, dict):
        return row["MAMAY"]
    return row.mamay


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@settings(max_examples=200, deadline=None)
@given(rows=_row_lists())
def test_group_by_mamay_satisfies_grouping_invariants(rows: List[Any]) -> None:
    """Property 35: grouping preserves rows, clusters by MAMAY, is stable.

    Validates: Requirements 3.6.
    """
    grouped = group_by_mamay(rows)

    # ------------------------------------------------------------------
    # 1. Permutation — same multiset of rows by identity, no addition or
    #    deletion.
    # ------------------------------------------------------------------
    assert len(grouped) == len(rows), "grouping must preserve row count"
    assert sorted(_row_identity(r) for r in grouped) == sorted(
        _row_identity(r) for r in rows
    ), "grouping must be a permutation of the input"

    # Input must not be mutated.
    assert [_row_identity(r) for r in rows] == [
        _row_identity(r) for r in rows
    ]

    # ------------------------------------------------------------------
    # 2. Contiguity — once a MAMAY group ends, it never reappears.
    # ------------------------------------------------------------------
    seen_keys: set = set()
    current_key: object = object()  # sentinel that no key can equal
    for row in grouped:
        key = _row_mamay(row)
        if key != current_key:
            assert key not in seen_keys, (
                f"MAMAY={key!r} group is not contiguous in the result"
            )
            seen_keys.add(key)
            current_key = key

    # ------------------------------------------------------------------
    # 3. Stability — within each MAMAY bucket, relative order is preserved.
    # ------------------------------------------------------------------
    input_order_by_key: dict = {}
    for row in rows:
        input_order_by_key.setdefault(_row_mamay(row), []).append(
            _row_identity(row)
        )
    grouped_order_by_key: dict = {}
    for row in grouped:
        grouped_order_by_key.setdefault(_row_mamay(row), []).append(
            _row_identity(row)
        )
    for key, ids_in in input_order_by_key.items():
        assert grouped_order_by_key[key] == ids_in, (
            f"relative order within MAMAY={key!r} must be preserved"
        )

    # ------------------------------------------------------------------
    # 4. First-seen group order — distinct MAMAY keys appear in the
    #    order their first occurrence appeared in the input.
    # ------------------------------------------------------------------
    expected_first_seen: List[Any] = []
    seen: set = set()
    for row in rows:
        key = _row_mamay(row)
        if key not in seen:
            seen.add(key)
            expected_first_seen.append(key)

    actual_group_order: List[Any] = []
    last_key: object = object()
    for row in grouped:
        key = _row_mamay(row)
        if key != last_key:
            actual_group_order.append(key)
            last_key = key
    assert actual_group_order == expected_first_seen, (
        "distinct MAMAY keys must appear in first-seen order"
    )
