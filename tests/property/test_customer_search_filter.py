"""Property test for the dashboard's customer search filter (task 13.5).

**Property 32: Customer search filter soundness**

For any customer list ``C`` and any query ``q``,
``server.app.views.customers_page.search(C, q)`` must satisfy:

1. **Subset property** — every record returned by ``search(C, q)`` belongs to
   ``C`` (the result is a subsequence of the input, no fabricated rows).
2. **Match property** — for every returned record, the query ``q``
   (case-insensitive, after stripping leading/trailing whitespace) appears
   as a substring of either ``HOTEN`` or ``SODIENTHOAI``.
3. **Empty-query property** — when ``q`` is the empty string or contains
   only whitespace, the result equals the full input list (Req 3.2).

The customers_page module is loaded by file path so this property test does
not depend on PyQt5 (the parent ``views`` package eagerly imports
``MainWindow`` which requires Qt). The same loading trick is used by
``tests/unit/test_customers_page.py``.

**Validates: Requirements 3.2**
"""
from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional

import pytest
from hypothesis import given, settings, strategies as st


# ---------------------------------------------------------------------------
# Module loader — bypass ``server.app.views.__init__`` to avoid PyQt5.
# ---------------------------------------------------------------------------


def _load_customers_page():
    project_root = Path(__file__).resolve().parents[2]
    module_path = project_root / "server" / "app" / "views" / "customers_page.py"
    spec = importlib.util.spec_from_file_location(
        "customers_page_under_property_test", module_path
    )
    assert spec is not None and spec.loader is not None, "customers_page not found"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_customers_page = _load_customers_page()
search = _customers_page.search


# ---------------------------------------------------------------------------
# Customer record + strategies
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Customer:
    """Lightweight stand-in for ``server.app.repositories.khachhang_repo.Khachhang``.

    ``search`` only inspects ``hoten`` and ``sodienthoai``, so we only need
    those two attributes to faithfully exercise the filter contract.
    """

    hoten: str
    sodienthoai: Optional[str]


# Characters that may appear in HOTEN / SODIENTHOAI / queries. We mix
# ASCII letters (so case-folding is exercised), digits (phone numbers) and
# a handful of Vietnamese diacritics taken from the unit-test corpus so the
# generator covers realistic inputs without producing astronomically rare
# strings.
_NAME_ALPHABET = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    " -._'"
    "ăâđêôơưĂÂĐÊÔƠƯ"
    "áàảãạéèẻẽẹíìỉĩịóòỏõọúùủũụýỳỷỹỵ"
)

_PHONE_ALPHABET = "0123456789+-() "

_QUERY_ALPHABET = _NAME_ALPHABET + _PHONE_ALPHABET


_HOTEN_STRATEGY = st.text(alphabet=_NAME_ALPHABET, min_size=0, max_size=24)
_PHONE_STRATEGY = st.one_of(
    st.none(),
    st.text(alphabet=_PHONE_ALPHABET, min_size=0, max_size=18),
)


def _customer_strategy() -> st.SearchStrategy[_Customer]:
    return st.builds(_Customer, hoten=_HOTEN_STRATEGY, sodienthoai=_PHONE_STRATEGY)


_CUSTOMER_LIST_STRATEGY = st.lists(_customer_strategy(), min_size=0, max_size=20)


# Plain queries cover the full ``q`` space; the suite below also draws
# whitespace-only queries explicitly so the empty-list contract is hit.
_QUERY_STRATEGY = st.text(alphabet=_QUERY_ALPHABET, min_size=0, max_size=12)

_WHITESPACE_QUERY_STRATEGY = st.text(alphabet=" \t\n\r", min_size=0, max_size=6)


# ---------------------------------------------------------------------------
# Reference oracle
# ---------------------------------------------------------------------------


def _matches(customer: _Customer, needle: str) -> bool:
    """Reference predicate mirroring :func:`search`'s contract."""
    if needle == "":
        return True
    hoten = (customer.hoten or "").lower()
    phone = (customer.sodienthoai or "").lower()
    return needle in hoten or needle in phone


def _normalise(query: str) -> str:
    return query.strip().lower()


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(customers=_CUSTOMER_LIST_STRATEGY, q=_QUERY_STRATEGY)
@settings(max_examples=200)
def test_search_result_is_a_subset_of_input(
    customers: List[_Customer], q: str
) -> None:
    """**Subset property** — ``search(C, q) ⊆ C``.

    Validates: Requirements 3.2
    """
    result = search(customers, q)
    # ``identity-aware`` membership: every returned record must be one of
    # the original input objects (no synthetic rows).
    for record in result:
        assert any(record is original for original in customers), (
            "search returned a record not present in the input list"
        )


@pytest.mark.property
@given(customers=_CUSTOMER_LIST_STRATEGY, q=_QUERY_STRATEGY)
@settings(max_examples=200)
def test_every_returned_record_matches_query_case_insensitively(
    customers: List[_Customer], q: str
) -> None:
    """**Match property** — every returned record contains ``q`` (case-insensitive).

    Validates: Requirements 3.2
    """
    needle = _normalise(q)
    result = search(customers, q)
    for record in result:
        assert _matches(record, needle), (
            f"record {record!r} returned for query {q!r} (needle={needle!r}) "
            "does not contain the needle in HOTEN or SODIENTHOAI"
        )


@pytest.mark.property
@given(customers=_CUSTOMER_LIST_STRATEGY, q=_WHITESPACE_QUERY_STRATEGY)
@settings(max_examples=100)
def test_empty_or_whitespace_query_returns_full_list(
    customers: List[_Customer], q: str
) -> None:
    """**Empty-query property** — whitespace-only ``q`` returns the entire input.

    Order must be preserved and the result must contain exactly the same
    records as the input.

    Validates: Requirements 3.2
    """
    result = search(customers, q)
    assert result == list(customers)
    # Result must be a fresh list — caller mutation must not affect the input.
    assert result is not customers


@pytest.mark.property
@given(customers=_CUSTOMER_LIST_STRATEGY, q=_QUERY_STRATEGY)
@settings(max_examples=100)
def test_search_preserves_input_order(
    customers: List[_Customer], q: str
) -> None:
    """The returned subset must keep the relative order of the input list.

    This strengthens the subset property: ``result`` is a *subsequence* of
    ``customers``, not merely a multiset subset.

    Validates: Requirements 3.2
    """
    result = search(customers, q)
    # Walk the input once; every result element must appear in order.
    cursor = 0
    for record in result:
        while cursor < len(customers) and customers[cursor] is not record:
            cursor += 1
        assert cursor < len(customers), (
            "search result violates the input order (subsequence property)"
        )
        cursor += 1


@pytest.mark.property
@given(customers=_CUSTOMER_LIST_STRATEGY, q=_QUERY_STRATEGY)
@settings(max_examples=100)
def test_search_is_idempotent_on_subset(
    customers: List[_Customer], q: str
) -> None:
    """Re-running the filter on an already-filtered list is a no-op.

    Direct corollary of the match + subset properties: every record in
    ``search(C, q)`` already matches ``q``, so filtering it again must
    return the same list.

    Validates: Requirements 3.2
    """
    once = search(customers, q)
    twice = search(once, q)
    assert twice == once


@pytest.mark.property
@given(customers=_CUSTOMER_LIST_STRATEGY)
@settings(max_examples=50)
def test_none_query_raises_typeerror(customers: List[_Customer]) -> None:
    """The helper rejects ``None`` queries (callers must coerce to string).

    Validates: Requirements 3.2
    """
    with pytest.raises(TypeError):
        search(customers, None)  # type: ignore[arg-type]


@pytest.mark.property
@given(
    customers=_CUSTOMER_LIST_STRATEGY,
    q=_QUERY_STRATEGY,
)
@settings(max_examples=100)
def test_search_matches_reference_oracle(
    customers: List[_Customer], q: str
) -> None:
    """Cross-check ``search`` against an independent reference implementation.

    The oracle re-derives the expected result from the contract (subset +
    case-insensitive substring match on HOTEN/SODIENTHOAI, with the
    empty-query short-circuit) so any deviation in the helper surfaces as
    a Hypothesis-shrunk counter-example.

    Validates: Requirements 3.2
    """
    needle = _normalise(q)
    expected = [c for c in customers if _matches(c, needle)]
    actual = search(customers, q)
    assert actual == expected
