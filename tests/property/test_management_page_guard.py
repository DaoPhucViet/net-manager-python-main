"""Property test for the dashboard navigation guard.

Covers task 4.5 of the game-cafe-system-revamp spec.

**Property 31: Management page guard**

For any ``(page, auth_state)`` pair, ``guard(page, auth_state)`` returns
``"authenticated"`` if and only if *auth_state* is non-falsy AND exposes a
non-empty operator id (``operator_id``, ``MANV``, ``ma_nhan_vien`` or ``id``);
``"unauthenticated"`` otherwise.

The auth_state strategy intentionally covers both ``dict`` and dataclass
shapes (and an arbitrary object shape for good measure) so the property
holds across every concrete representation actually used by the dashboard.

**Validates: Requirements 13.5**
"""
from __future__ import annotations

import dataclasses
import importlib.util
from pathlib import Path
from typing import Any, Optional

import pytest
from hypothesis import given, strategies as st


def _load_auth_guard():
    """Load ``server.app.controllers.auth_guard`` without triggering the parent
    ``controllers`` package, whose ``__init__`` eagerly imports PyQt-dependent
    modules that are not required for this property test."""
    project_root = Path(__file__).resolve().parents[2]
    module_path = project_root / "server" / "app" / "controllers" / "auth_guard.py"
    spec = importlib.util.spec_from_file_location("server_auth_guard", module_path)
    assert spec is not None and spec.loader is not None, "auth_guard module not found"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_auth_guard = _load_auth_guard()
guard = _auth_guard.guard

# Mirror the field list from ``server.app.controllers.auth_guard``. Kept
# in sync manually so that this test fails loudly if the implementation
# changes the recognised id fields without updating the property.
_OPERATOR_ID_FIELDS: tuple[str, ...] = (
    "operator_id",
    "MANV",
    "ma_nhan_vien",
    "id",
)

# A representative slice of the management pages enumerated in the design's
# "Server_Dashboard pages" section. Property 31 is parameterised over the
# entire page set, but the guard does not vary its answer with ``page``, so
# any sample drawn from this list exercises the property faithfully.
_MANAGEMENT_PAGES = (
    "machines",
    "customers",
    "sessions",
    "revenue",
    "activity_history",
    "services",
    "analytics",
    "configuration",
)


# ---------------------------------------------------------------------------
# Reference oracle
# ---------------------------------------------------------------------------


def _is_non_empty_operator_id(value: Any) -> bool:
    """Reference predicate matching the implementation's contract.

    A value qualifies as a non-empty operator id when it is:
      * not ``None``
      * not a ``bool`` (rejected explicitly so ``True`` cannot impersonate
        an integer id)
      * not an empty / whitespace-only string
      * not the integer ``0``
      * otherwise truthy
    """
    if value is None:
        return False
    if isinstance(value, bool):
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, int):
        return value != 0
    return bool(value)


def _expected_result(auth_state: Any) -> str:
    """Compute the expected guard result from first principles."""
    if not auth_state:
        return "unauthenticated"

    if isinstance(auth_state, dict):
        for field in _OPERATOR_ID_FIELDS:
            if field in auth_state and _is_non_empty_operator_id(auth_state[field]):
                return "authenticated"
        return "unauthenticated"

    if dataclasses.is_dataclass(auth_state) and not isinstance(auth_state, type):
        declared = {f.name for f in dataclasses.fields(auth_state)}
        for field in _OPERATOR_ID_FIELDS:
            if field in declared and _is_non_empty_operator_id(getattr(auth_state, field)):
                return "authenticated"
        return "unauthenticated"

    # Generic object: attribute access, mirroring the implementation.
    for field in _OPERATOR_ID_FIELDS:
        value = getattr(auth_state, field, None)
        if value is not None and _is_non_empty_operator_id(value):
            return "authenticated"
    return "unauthenticated"


# ---------------------------------------------------------------------------
# Auth-state shapes
# ---------------------------------------------------------------------------


@dataclasses.dataclass
class _OperatorAuthState:
    """Dataclass shape used by some dashboard controllers."""

    operator_id: Optional[int] = None
    MANV: Optional[int] = None
    ma_nhan_vien: Optional[int] = None
    id: Optional[int] = None
    name: Optional[str] = None


class _OperatorAuthObject:
    """Plain object shape used by code paths that build the auth state ad hoc."""

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)


# Strategies for individual operator-id values. We mix valid and invalid
# values so the property exercises both branches of the iff.
_VALID_OPERATOR_IDS = st.one_of(
    st.integers(min_value=1, max_value=2**31 - 1),
    st.integers(max_value=-1),
    st.text(min_size=1, max_size=20).filter(lambda s: s.strip() != ""),
)

_INVALID_OPERATOR_IDS = st.one_of(
    st.none(),
    st.just(0),
    st.booleans(),  # both True and False — booleans must never authenticate
    st.text(max_size=5).filter(lambda s: s.strip() == ""),
)

_OPERATOR_ID_VALUES = st.one_of(_VALID_OPERATOR_IDS, _INVALID_OPERATOR_IDS)


def _dict_auth_state_strategy() -> st.SearchStrategy[dict]:
    """Generate dict-shaped auth states.

    The dict may contain any subset of the recognised id fields plus arbitrary
    noise keys, so the property covers both the populated and the empty cases.
    """
    id_fields_subset = st.lists(
        st.sampled_from(_OPERATOR_ID_FIELDS), min_size=0, max_size=len(_OPERATOR_ID_FIELDS), unique=True
    )

    @st.composite
    def _build(draw):
        chosen_fields = draw(id_fields_subset)
        payload: dict[str, Any] = {}
        for field in chosen_fields:
            payload[field] = draw(_OPERATOR_ID_VALUES)
        # Noise keys must not influence the result.
        noise_keys = draw(
            st.lists(
                st.text(min_size=1, max_size=8).filter(lambda s: s not in _OPERATOR_ID_FIELDS),
                max_size=3,
                unique=True,
            )
        )
        for key in noise_keys:
            payload[key] = draw(st.one_of(st.none(), st.integers(), st.text(max_size=8)))
        return payload

    return _build()


def _dataclass_auth_state_strategy() -> st.SearchStrategy[_OperatorAuthState]:
    """Generate dataclass-shaped auth states with all four id fields populated."""
    return st.builds(
        _OperatorAuthState,
        operator_id=st.one_of(st.none(), _OPERATOR_ID_VALUES),
        MANV=st.one_of(st.none(), _OPERATOR_ID_VALUES),
        ma_nhan_vien=st.one_of(st.none(), _OPERATOR_ID_VALUES),
        id=st.one_of(st.none(), _OPERATOR_ID_VALUES),
        name=st.one_of(st.none(), st.text(max_size=10)),
    )


def _object_auth_state_strategy() -> st.SearchStrategy[_OperatorAuthObject]:
    """Generate plain-object auth states exposing a random subset of id fields."""

    @st.composite
    def _build(draw):
        chosen_fields = draw(
            st.lists(
                st.sampled_from(_OPERATOR_ID_FIELDS),
                min_size=0,
                max_size=len(_OPERATOR_ID_FIELDS),
                unique=True,
            )
        )
        kwargs: dict[str, Any] = {}
        for field in chosen_fields:
            kwargs[field] = draw(_OPERATOR_ID_VALUES)
        return _OperatorAuthObject(**kwargs)

    return _build()


def _falsy_auth_state_strategy() -> st.SearchStrategy[Any]:
    """Falsy values that must always resolve to ``unauthenticated``."""
    return st.sampled_from([None, {}, "", 0, [], (), False])


_AUTH_STATE_STRATEGY = st.one_of(
    _falsy_auth_state_strategy(),
    _dict_auth_state_strategy(),
    _dataclass_auth_state_strategy(),
    _object_auth_state_strategy(),
)

_PAGE_STRATEGY = st.sampled_from(_MANAGEMENT_PAGES)


# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(page=_PAGE_STRATEGY, auth_state=_AUTH_STATE_STRATEGY)
def test_guard_returns_one_of_two_documented_results(page: str, auth_state: Any) -> None:
    """``guard`` is total — it always returns one of the two documented values."""
    assert guard(page, auth_state) in {"authenticated", "unauthenticated"}


@pytest.mark.property
@given(page=_PAGE_STRATEGY, auth_state=_AUTH_STATE_STRATEGY)
def test_guard_matches_iff_specification(page: str, auth_state: Any) -> None:
    """The guard authenticates iff *auth_state* is non-falsy AND has a non-empty operator id."""
    actual = guard(page, auth_state)
    expected = _expected_result(auth_state)
    assert actual == expected


@pytest.mark.property
@given(page=_PAGE_STRATEGY, auth_state=_falsy_auth_state_strategy())
def test_guard_rejects_every_falsy_auth_state(page: str, auth_state: Any) -> None:
    """A falsy *auth_state* must never authenticate, regardless of *page*."""
    assert guard(page, auth_state) == "unauthenticated"


@pytest.mark.property
@given(
    page=_PAGE_STRATEGY,
    field=st.sampled_from(_OPERATOR_ID_FIELDS),
    operator_id=_VALID_OPERATOR_IDS,
)
def test_guard_authenticates_dict_with_valid_operator_id(
    page: str, field: str, operator_id: Any
) -> None:
    """A dict carrying any single recognised id field with a valid value authenticates."""
    auth_state = {field: operator_id}
    assert guard(page, auth_state) == "authenticated"


@pytest.mark.property
@given(
    page=_PAGE_STRATEGY,
    field=st.sampled_from(_OPERATOR_ID_FIELDS),
    operator_id=_INVALID_OPERATOR_IDS,
)
def test_guard_rejects_dict_with_invalid_operator_id(
    page: str, field: str, operator_id: Any
) -> None:
    """A dict whose only recognised id field is invalid must not authenticate."""
    auth_state = {field: operator_id}
    # The dict itself must be non-empty so the guard reaches the id-extraction step.
    assert guard(page, auth_state) == "unauthenticated"


@pytest.mark.property
@given(page=_PAGE_STRATEGY, auth_state=_dataclass_auth_state_strategy())
def test_guard_matches_specification_for_dataclass_shape(
    page: str, auth_state: _OperatorAuthState
) -> None:
    """The iff property holds for the dataclass shape used by some controllers."""
    actual = guard(page, auth_state)
    expected = _expected_result(auth_state)
    assert actual == expected
