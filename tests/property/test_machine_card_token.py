"""Property test for the machine card colour token mapping.

Covers task 12.5 of the game-cafe-system-revamp spec.

**Property 40: Machine card colour token**

For any ``TRANGTHAI`` value, :func:`server.app.views.machine_card.status_token`
returns one of the four documented design tokens
(``idle``, ``in-use``, ``error``, ``offline``) and follows the documented
mapping for the known Vietnamese status strings:

* ``TRỐNG``        -> ``idle``
* ``ĐANG SỬ DỤNG`` -> ``in-use``
* ``BẢO TRÌ``      -> ``error``
* ``KHÓA``         -> ``error``
* ``OFFLINE``      -> ``offline``

The four design tokens are also pairwise distinct, so the operator can
visually disambiguate any two machine states by colour alone.

The module is loaded by file path to bypass ``server/app/views/__init__.py``
which currently imports the legacy ``main_window`` module that depends on
PyQt6. The same loading trick is used by ``tests/unit/test_machine_card.py``.

**Validates: Requirements 1.4**
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from hypothesis import given, strategies as st

pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Module loading helper — bypasses the package ``__init__`` so this test does
# not pull in PyQt6-only legacy modules.
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "server"
    / "app"
    / "views"
    / "machine_card.py"
)


def _load_machine_card_module():
    spec = importlib.util.spec_from_file_location(
        "machine_card_for_property_test", _MODULE_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_machine_card = _load_machine_card_module()
status_token = _machine_card.status_token
VALID_TOKENS = _machine_card.VALID_TOKENS


# ---------------------------------------------------------------------------
# Documented mapping from Vietnamese ``TRANGTHAI`` strings to design tokens.
# This is the single source of truth referenced by Req 1.4 and the design's
# "Token" table in design.md.
# ---------------------------------------------------------------------------

_KNOWN_MAPPING: dict[str, str] = {
    "TRỐNG": "idle",
    "ĐANG SỬ DỤNG": "in-use",
    "BẢO TRÌ": "error",
    "KHÓA": "error",
    "OFFLINE": "offline",
}


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

# Generate arbitrary Unicode strings — the helper must never raise and must
# always return one of the four valid tokens, even for inputs that look
# nothing like the documented status values.
_ARBITRARY_TRANGTHAI = st.one_of(
    st.none(),
    st.text(min_size=0, max_size=64),
)

# Generate the documented values together with random whitespace padding so
# we cover the ``str.strip()`` branch of the helper as part of the property.
_KNOWN_TRANGTHAI_WITH_PADDING = st.tuples(
    st.sampled_from(sorted(_KNOWN_MAPPING.keys())),
    st.text(alphabet=" \t\n\r", min_size=0, max_size=4),
    st.text(alphabet=" \t\n\r", min_size=0, max_size=4),
).map(lambda triple: f"{triple[1]}{triple[0]}{triple[2]}")


# ---------------------------------------------------------------------------
# Property 40
# ---------------------------------------------------------------------------


@given(trangthai=_ARBITRARY_TRANGTHAI)
def test_status_token_always_returns_one_of_four_documented_tokens(
    trangthai,
) -> None:
    """``status_token`` always returns one of the four design tokens.

    This is the universal half of Property 40: regardless of what value the
    PresenceTracker or ``MAYTRAM.TRANGTHAI`` column emits, the operator UI
    must never display an unknown colour token.
    """
    token = status_token(trangthai)
    assert token in VALID_TOKENS


@given(padded=_KNOWN_TRANGTHAI_WITH_PADDING)
def test_status_token_follows_documented_mapping_for_known_values(
    padded: str,
) -> None:
    """Known ``TRANGTHAI`` values map to their documented tokens.

    Whitespace around the value is stripped before lookup so that
    realtime payloads with stray padding still resolve correctly.
    """
    expected = _KNOWN_MAPPING[padded.strip()]
    assert status_token(padded) == expected


def test_documented_tokens_are_pairwise_distinct_subset_of_valid_tokens() -> None:
    """The four design tokens are pairwise distinct.

    This is the second clause of Property 40: the four documented tokens
    must remain visually disambiguable. The mapping uses ``error`` for both
    ``BẢO TRÌ`` and ``KHÓA`` by design, so we check distinctness on the set
    of tokens, not on the codomain of the mapping per status.
    """
    documented_tokens = set(_KNOWN_MAPPING.values())
    assert documented_tokens == {"idle", "in-use", "error", "offline"}
    # ``VALID_TOKENS`` is the public set of legal token names; the four
    # documented tokens must equal this set exactly.
    assert documented_tokens == set(VALID_TOKENS)
    # Pairwise distinct means the set has the same cardinality as the list.
    assert len(documented_tokens) == 4
