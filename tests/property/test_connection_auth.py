"""Property-based tests for connection authentication.

Implements **Property 4: Connection authentication** from the
``game-cafe-system-revamp`` design document.

Validates: Requirements 4.7, 10.3, 13.4

The property states that for any (token, mamay) pair:

* ``verify_machine_token(t)`` returns the correct ``MAMAY`` if and only if
  ``t`` matches a stored row whose ``TRANGTHAI = 'ÁP DỤNG'``.
* After ``revoke_machine_token(mamay)``, every token previously issued for
  that ``mamay`` fails verification (returns ``None``).

The namespace-level rejection of operator commands arriving on ``/operator``
(part of Requirement 13.4) is tested at the socket layer in tasks 5.7 / 9.x.
This module focuses on the token verification properties only, as instructed
in task 4.3.

The tests reuse the in-memory ``FakeKhachhangRepo`` and ``FakeMachineTokenRepo``
fakes from ``tests/unit/test_auth_service.py`` so the property exercises the
real ``AuthService`` without touching a live database.
"""
from __future__ import annotations

import asyncio
import hashlib
import string
from typing import Dict, List, Tuple

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.auth_service import (
    AuthService,
    TOKEN_BYTES,
    TOKEN_STATE_ACTIVE,
    TOKEN_STATE_REVOKED,
    hash_token,
)
from tests.unit.test_auth_service import FakeKhachhangRepo, FakeMachineTokenRepo


pytestmark = pytest.mark.property


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run(coro):
    """Synchronously drive an async coroutine inside a Hypothesis example."""
    return asyncio.run(coro)


def _fresh_service() -> Tuple[AuthService, FakeMachineTokenRepo]:
    repo = FakeMachineTokenRepo()
    service = AuthService(FakeKhachhangRepo(), repo)
    return service, repo


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Distinct machine identifiers that fit comfortably into ``MAYTRAM.MAMAY``.
_mamay = st.integers(min_value=1, max_value=10_000)

# A list of unique machine ids, sized to keep examples fast.
_mamay_set = st.lists(_mamay, min_size=1, max_size=6, unique=True)

# Hex-encoded tokens of the same shape produced by ``issue_machine_token``
# (32 random bytes -> 64 lowercase hex characters). Used to generate tokens
# that are guaranteed NOT to match any stored row.
_random_token_hex = st.text(
    alphabet=string.hexdigits.lower(),
    min_size=TOKEN_BYTES * 2,
    max_size=TOKEN_BYTES * 2,
)

# Arbitrary garbage tokens (any length, any content) to exercise the
# ``verify_machine_token`` rejection branch on malformed input.
_arbitrary_token = st.one_of(
    st.text(min_size=1, max_size=128),
    _random_token_hex,
)


# ---------------------------------------------------------------------------
# Property 4 — happy path: only ``ÁP DỤNG`` rows verify
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(machines=_mamay_set)
@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_active_tokens_resolve_to_their_mamay(machines: List[int]) -> None:
    """Validates: Requirements 4.7, 13.4

    For every machine in ``machines``, ``issue_machine_token`` followed by
    ``verify_machine_token`` returns the originating ``MAMAY``. No active
    token is ever resolved to a different machine.
    """
    service, _repo = _fresh_service()

    issued: Dict[str, int] = {}
    for mamay in machines:
        token = _run(service.issue_machine_token(mamay))
        issued[token] = mamay

    for token, mamay in issued.items():
        assert _run(service.verify_machine_token(token)) == mamay

    # Cross-check: no token resolves to a foreign mamay.
    for token, mamay in issued.items():
        for other in machines:
            if other == mamay:
                continue
            # The token does not encode its mamay anywhere; verifying still
            # has to return the original owner only.
            assert _run(service.verify_machine_token(token)) != other


# ---------------------------------------------------------------------------
# Property 4 — revocation invalidates every prior token for that mamay
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(mamay=_mamay, reissue_count=st.integers(min_value=1, max_value=4))
@settings(
    max_examples=50,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_revoke_invalidates_every_prior_token_for_that_mamay(
    mamay: int, reissue_count: int
) -> None:
    """Validates: Requirements 4.7, 10.3

    After ``revoke_machine_token(mamay)``, no previously issued token for
    that ``mamay`` verifies — including tokens that were superseded by a
    later ``issue_machine_token`` call (those rows are flipped to
    ``THU HỒI`` automatically) as well as the most recent active token.
    """
    service, repo = _fresh_service()

    issued_tokens: List[str] = []
    for _ in range(reissue_count):
        issued_tokens.append(_run(service.issue_machine_token(mamay)))

    # Sanity: the latest token is currently active.
    assert _run(service.verify_machine_token(issued_tokens[-1])) == mamay

    _run(service.revoke_machine_token(mamay))

    # Every issued plaintext is no longer accepted.
    for token in issued_tokens:
        assert _run(service.verify_machine_token(token)) is None

    # And every persisted row for that mamay is now in the revoked state.
    rows_for_mamay = [r for r in repo.all_rows() if r.mamay == mamay]
    assert rows_for_mamay, "expected at least one persisted row"
    assert all(r.trangthai == TOKEN_STATE_REVOKED for r in rows_for_mamay)
    assert all(r.ngaythuhoi is not None for r in rows_for_mamay)


# ---------------------------------------------------------------------------
# Property 4 — revoking one machine never invalidates another
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(machines=st.lists(_mamay, min_size=2, max_size=5, unique=True))
@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_revoke_is_scoped_to_target_mamay(machines: List[int]) -> None:
    """Validates: Requirements 4.7

    Revoking the token for one machine must not affect tokens issued for
    any other machine.
    """
    service, _repo = _fresh_service()

    tokens: Dict[int, str] = {
        m: _run(service.issue_machine_token(m)) for m in machines
    }

    target = machines[0]
    _run(service.revoke_machine_token(target))

    # Target machine token rejected.
    assert _run(service.verify_machine_token(tokens[target])) is None

    # All other machines still authenticate to their original mamay.
    for m in machines[1:]:
        assert _run(service.verify_machine_token(tokens[m])) == m


# ---------------------------------------------------------------------------
# Property 4 — random / unknown tokens never authenticate
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(
    machines=_mamay_set,
    bogus=_arbitrary_token,
)
@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_unknown_tokens_are_rejected(machines: List[int], bogus: str) -> None:
    """Validates: Requirements 4.7, 13.4

    Tokens whose SHA-256 hash does not match any stored row are rejected
    regardless of how many active rows exist for unrelated machines.
    """
    service, _repo = _fresh_service()

    # Populate the repo with active tokens for unrelated machines.
    issued_hashes = set()
    for m in machines:
        plaintext = _run(service.issue_machine_token(m))
        issued_hashes.add(hash_token(plaintext))

    # Skip the rare case where Hypothesis happens to generate one of the
    # plaintext tokens we just issued.
    if hash_token(bogus) in issued_hashes:
        return

    assert _run(service.verify_machine_token(bogus)) is None


# ---------------------------------------------------------------------------
# Property 4 — re-issuing produces a fresh token; the previous one is gone
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(mamay=_mamay)
@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
def test_reissue_invalidates_previous_token(mamay: int) -> None:
    """Validates: Requirements 4.7

    Each ``issue_machine_token`` call revokes any prior active row for the
    same ``mamay`` so that exactly one token is accepted at any time. The
    old plaintext must no longer authenticate; the new plaintext must.
    """
    service, repo = _fresh_service()

    first = _run(service.issue_machine_token(mamay))
    second = _run(service.issue_machine_token(mamay))

    assert first != second
    assert _run(service.verify_machine_token(first)) is None
    assert _run(service.verify_machine_token(second)) == mamay

    # Exactly one active row per ``MAMAY`` invariant.
    active_rows = [
        r
        for r in repo.all_rows()
        if r.mamay == mamay and r.trangthai == TOKEN_STATE_ACTIVE
    ]
    assert len(active_rows) == 1
    assert active_rows[0].token_hash == hashlib.sha256(second.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Property 4 — empty / None / non-string tokens are rejected
# ---------------------------------------------------------------------------


@pytest.mark.property
@given(blank=st.sampled_from(["", None]))
@settings(max_examples=10, deadline=None)
def test_empty_or_none_token_is_rejected(blank) -> None:  # type: ignore[no-untyped-def]
    """Validates: Requirements 4.7, 13.4

    ``None`` and the empty string can never satisfy the active-row
    predicate, regardless of repository state.
    """
    service, _repo = _fresh_service()
    _run(service.issue_machine_token(1))  # populate at least one active row

    assert _run(service.verify_machine_token(blank)) is None
