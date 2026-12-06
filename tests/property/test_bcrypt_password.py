"""Property test for bcrypt password storage in ``AuthService``.

Covers task 4.2 of the game-cafe-system-revamp spec.

**Property 28: Bcrypt password storage**

*For any* plaintext password ``p``, ``AuthService.set_password(c, p)`` stores
a value ``h`` in ``KHACHHANG.MATKHAU`` such that:

* ``h`` begins with ``$2b$NN$`` where ``NN >= 12``;
* ``bcrypt.checkpw(p, h) == True``;
* ``h != p``.

The test drives the real :class:`AuthService` through the in-memory
``FakeKhachhangRepo`` / ``FakeMachineTokenRepo`` already used by
``tests/unit/test_auth_service.py`` so the assertion is performed against the
exact bytes that would be persisted to the ``KHACHHANG.MATKHAU`` column.

**Validates: Requirements 13.1**
"""
from __future__ import annotations

import asyncio
import re
from decimal import Decimal

import bcrypt
import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from server.app.services.auth_service import AuthService, BCRYPT_ROUNDS
from tests.unit.test_auth_service import (
    FakeKhachhangRepo,
    FakeMachineTokenRepo,
    _make_customer,
)


pytestmark = pytest.mark.property


# bcrypt rejects passwords containing NUL bytes and silently truncates inputs
# longer than 72 bytes when encoded as UTF-8. The strategy therefore avoids
# NUL and constrains the byte length so every example exercises a complete
# round-trip rather than the truncation edge case that lies outside Property 28.
_BCRYPT_MAX_BYTES = 72
_PASSWORD_TEXT = st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),  # exclude lone surrogates
        blacklist_characters="\x00",
    ),
    min_size=1,
    max_size=_BCRYPT_MAX_BYTES,
).filter(lambda s: len(s.encode("utf-8")) <= _BCRYPT_MAX_BYTES)


_BCRYPT_HEADER = re.compile(r"^\$2b\$(\d{2})\$")


def _build_service() -> tuple[AuthService, FakeKhachhangRepo, int]:
    customer = _make_customer(makhachhang=1, matkhau=None, sodu=Decimal("0.00"))
    khachhang = FakeKhachhangRepo([customer])
    service = AuthService(khachhang, FakeMachineTokenRepo())
    return service, khachhang, customer.makhachhang


@pytest.mark.property
@settings(
    # bcrypt at cost 12 takes ~250ms per hash; cap example count and disable
    # the per-test deadline so the property test still finishes in reasonable
    # time without flaking on slower machines.
    max_examples=15,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(plaintext=_PASSWORD_TEXT)
def test_set_password_stores_bcrypt_hash_with_required_cost(plaintext: str) -> None:
    """Property 28: stored hash conforms to ``$2b$NN$`` with ``NN >= 12``,
    is verifiable via ``bcrypt.checkpw`` and is never equal to the plaintext."""
    service, khachhang, makhachhang = _build_service()

    asyncio.run(service.set_password(makhachhang, plaintext))

    stored = asyncio.run(khachhang.get(makhachhang)).matkhau
    assert stored is not None, "set_password must persist a hash"

    # Hash format: $2b$NN$... where NN is the cost factor.
    match = _BCRYPT_HEADER.match(stored)
    assert match is not None, f"stored hash must start with $2b$NN$: {stored!r}"
    cost = int(match.group(1))
    assert cost >= 12, f"bcrypt cost factor must be >= 12, got {cost}"
    assert cost == BCRYPT_ROUNDS, (
        f"AuthService.BCRYPT_ROUNDS={BCRYPT_ROUNDS} must match the persisted cost {cost}"
    )

    # The stored value must never equal the plaintext password.
    assert stored != plaintext

    # The stored hash must verify against the original plaintext.
    assert bcrypt.checkpw(plaintext.encode("utf-8"), stored.encode("ascii"))
