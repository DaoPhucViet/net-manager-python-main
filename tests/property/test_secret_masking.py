"""Property test for the ``mask`` secret-redaction helper.

Covers task 1.3 of the game-cafe-system-revamp spec.

**Property 27: Secret masking**

For any secret string ``s``:

* ``mask(s)`` has the same length as ``s``;
* when ``len(s) >= 4``, the last four characters of the output equal
  ``s[-4:]`` and every preceding character is ``'*'``;
* when ``len(s) < 4``, the entire output is ``'*' * len(s)``.

The same helper is exported from both ``server.config.settings`` and
``client.config.settings``; this test exercises both implementations to
guarantee they agree.

**Validates: Requirements 12.3**
"""
from __future__ import annotations

import pytest
from hypothesis import given, strategies as st

from client.config.settings import mask as client_mask
from server.config.settings import mask as server_mask

# Both packages must expose an identical implementation of the helper.
MASK_IMPLEMENTATIONS = [
    pytest.param(server_mask, id="server.config.settings.mask"),
    pytest.param(client_mask, id="client.config.settings.mask"),
]

# Use the full Unicode range so the property is not limited to ASCII; this
# also covers surrogate-free code points that may appear in real secrets.
_SECRET_STRATEGY = st.text(min_size=0, max_size=200)


@pytest.mark.property
@pytest.mark.parametrize("mask", MASK_IMPLEMENTATIONS)
@given(secret=_SECRET_STRATEGY)
def test_mask_preserves_length(mask, secret: str) -> None:
    """``mask(s)`` must always have the same length as ``s``."""
    assert len(mask(secret)) == len(secret)


@pytest.mark.property
@pytest.mark.parametrize("mask", MASK_IMPLEMENTATIONS)
@given(secret=_SECRET_STRATEGY)
def test_mask_matches_specification(mask, secret: str) -> None:
    """``mask(s)`` must match the exact formula from Property 27."""
    masked = mask(secret)

    if len(secret) >= 4:
        expected = ("*" * (len(secret) - 4)) + secret[-4:]
    else:
        expected = "*" * len(secret)

    assert masked == expected


@pytest.mark.property
@pytest.mark.parametrize("mask", MASK_IMPLEMENTATIONS)
@given(secret=_SECRET_STRATEGY)
def test_mask_redacts_prefix_with_asterisks(mask, secret: str) -> None:
    """Every character at position ``i < len(s) - 4`` must be ``'*'``."""
    masked = mask(secret)
    redacted_prefix_length = max(0, len(secret) - 4)

    assert all(ch == "*" for ch in masked[:redacted_prefix_length])


@pytest.mark.property
@pytest.mark.parametrize("mask", MASK_IMPLEMENTATIONS)
@given(secret=_SECRET_STRATEGY)
def test_mask_keeps_last_four_when_long_enough(mask, secret: str) -> None:
    """When ``len(s) >= 4`` the trailing four characters must be preserved."""
    if len(secret) < 4:
        return  # Property 27 only constrains the suffix when len(s) >= 4.

    assert mask(secret)[-4:] == secret[-4:]


@pytest.mark.property
@pytest.mark.parametrize("mask", MASK_IMPLEMENTATIONS)
@given(secret=st.text(min_size=0, max_size=3))
def test_mask_fully_redacts_short_secrets(mask, secret: str) -> None:
    """Strings shorter than four characters must be fully redacted."""
    assert mask(secret) == "*" * len(secret)
