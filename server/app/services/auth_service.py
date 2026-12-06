"""Authentication service for the Game Cafe System Revamp.

Implements the contract described in the design document under
``Auth_Service`` (``server/app/services/auth_service.py``):

* ``set_password(makhachhang, plain)`` stores
  ``bcrypt.hashpw(plain, bcrypt.gensalt(rounds=12))`` into ``KHACHHANG.MATKHAU``.
* ``verify_customer(username, password)`` returns a :class:`CustomerAuthResult`.
* ``issue_machine_token(mamay)`` generates 32 random bytes encoded as 64 hex
  characters, persists the SHA-256 hash into ``MACHINE_TOKEN`` and returns the
  plaintext token to the caller.
* ``verify_machine_token(token)`` returns ``MAMAY`` only when the matching row
  has ``TRANGTHAI = 'ÁP DỤNG'``.
* ``revoke_machine_token(mamay)`` flips active rows for ``mamay`` to
  ``'THU HỒI'`` and stamps ``NGAYTHUHOI``.

The service depends only on
``server.app.repositories.KhachhangRepo`` and
``server.app.repositories.MachineTokenRepo`` so it can be unit-tested with
in-memory fakes.

Requirements: 4.7, 13.1.
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

import bcrypt

from ..repositories.khachhang_repo import Khachhang, KhachhangRepo
from ..repositories.machine_token_repo import MachineTokenRepo


# ---------------------------------------------------------------------------
# Tunables
# ---------------------------------------------------------------------------

# Bcrypt cost factor mandated by Requirement 13.1 / Property 28.
BCRYPT_ROUNDS: int = 12

# Number of random bytes used for a machine token before hex encoding.
# 32 bytes -> 64 hex characters of plaintext.
TOKEN_BYTES: int = 32

# State strings as stored in MACHINE_TOKEN.TRANGTHAI.
TOKEN_STATE_ACTIVE: str = "ÁP DỤNG"
TOKEN_STATE_REVOKED: str = "THU HỒI"


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CustomerAuthResult:
    """Outcome of :meth:`AuthService.verify_customer`.

    Mirrors the dataclass declared in ``design.md`` under
    *Domain dataclasses (server-side)*.
    """

    ok: bool
    makhachhang: Optional[int]
    hoten: Optional[str]
    sodu: Optional[Decimal]
    reason: Optional[str]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _to_bytes(value: str) -> bytes:
    """Encode ``value`` as UTF-8 bytes, raising on non-string input."""
    if not isinstance(value, str):
        raise TypeError("expected str")
    return value.encode("utf-8")


def _looks_like_bcrypt(stored: str) -> bool:
    """Return ``True`` when ``stored`` looks like a bcrypt hash.

    bcrypt hashes start with ``$2a$``, ``$2b$`` or ``$2y$`` followed by the
    cost and salt.  Anything else (e.g. legacy plaintext) is rejected up front
    so we never feed garbage to ``bcrypt.checkpw``.
    """
    return isinstance(stored, str) and stored.startswith(("$2a$", "$2b$", "$2y$"))


def hash_token(token: str) -> str:
    """Return the lowercase hex SHA-256 digest of ``token``."""
    return hashlib.sha256(_to_bytes(token)).hexdigest()


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class AuthService:
    """Authentication operations for customers and machine tokens."""

    def __init__(
        self,
        khachhang_repo: KhachhangRepo,
        machine_token_repo: MachineTokenRepo,
    ) -> None:
        self._khachhang = khachhang_repo
        self._machine_tokens = machine_token_repo

    # ---- Customer password handling -------------------------------------

    async def set_password(self, makhachhang: int, plain: str) -> None:
        """Hash ``plain`` with bcrypt and persist it into ``KHACHHANG.MATKHAU``.

        Property 28 mandates: cost factor ≥ 12, ``bcrypt.checkpw(plain, h)``
        succeeds, ``h != plain``.
        """
        if not isinstance(plain, str) or plain == "":
            raise ValueError("plain password must be a non-empty string")

        hashed = bcrypt.hashpw(_to_bytes(plain), bcrypt.gensalt(rounds=BCRYPT_ROUNDS))
        # bcrypt returns ``bytes``; ``MATKHAU`` is a string column.
        await self._khachhang.update_password(int(makhachhang), hashed.decode("ascii"))

    async def verify_customer(self, username: str, password: str) -> CustomerAuthResult:
        """Verify a customer's username/password against ``KHACHHANG``."""
        if not isinstance(username, str) or username == "":
            return CustomerAuthResult(False, None, None, None, "MISSING_USERNAME")
        if not isinstance(password, str) or password == "":
            return CustomerAuthResult(False, None, None, None, "MISSING_PASSWORD")

        row: Optional[Khachhang] = await self._khachhang.find_by_username(username)
        if row is None:
            return CustomerAuthResult(False, None, None, None, "USER_NOT_FOUND")

        if row.trangthai == "KHÓA":
            return CustomerAuthResult(False, None, None, None, "ACCOUNT_LOCKED")

        stored = row.matkhau
        if not stored or not _looks_like_bcrypt(stored):
            # Reject plaintext or legacy hashes outright; the migration script
            # in ``migrations/002_bcrypt_passwords.py`` is responsible for
            # upgrading them.
            return CustomerAuthResult(False, None, None, None, "INVALID_PASSWORD")

        try:
            ok = bcrypt.checkpw(_to_bytes(password), stored.encode("ascii"))
        except (ValueError, TypeError):
            return CustomerAuthResult(False, None, None, None, "INVALID_PASSWORD")

        if not ok:
            return CustomerAuthResult(False, None, None, None, "INVALID_PASSWORD")

        return CustomerAuthResult(
            ok=True,
            makhachhang=row.makhachhang,
            hoten=row.hoten,
            sodu=row.sodu,
            reason=None,
        )

    # ---- Machine tokens --------------------------------------------------

    async def issue_machine_token(self, mamay: int) -> str:
        """Generate a fresh machine token for ``mamay`` and persist its hash.

        Returns the plaintext token (64 hex characters). Any previously active
        token for the same machine is revoked so a single ``MAMAY`` never has
        two ``ÁP DỤNG`` rows simultaneously.
        """
        plaintext = secrets.token_hex(TOKEN_BYTES)
        digest = hash_token(plaintext)

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        # Revoke any existing active token before issuing a new one. This
        # keeps the ``find_active_by_machine`` query deterministic.
        await self._machine_tokens.revoke(int(mamay), now)
        await self._machine_tokens.insert(
            mamay=int(mamay),
            token_hash=digest,
            ngaytao=now,
            trangthai=TOKEN_STATE_ACTIVE,
        )
        return plaintext

    async def verify_machine_token(self, token: Optional[str]) -> Optional[int]:
        """Return ``MAMAY`` if ``token`` matches an ``ÁP DỤNG`` row, else ``None``."""
        if not isinstance(token, str) or token == "":
            return None

        digest = hash_token(token)
        row = await self._machine_tokens.find_by_hash(digest)
        if row is None:
            return None
        if row.trangthai != TOKEN_STATE_ACTIVE:
            return None
        return int(row.mamay)

    async def revoke_machine_token(self, mamay: int) -> None:
        """Flip every active token for ``mamay`` to ``THU HỒI``."""
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        await self._machine_tokens.revoke(int(mamay), now)


__all__ = [
    "AuthService",
    "CustomerAuthResult",
    "BCRYPT_ROUNDS",
    "TOKEN_BYTES",
    "TOKEN_STATE_ACTIVE",
    "TOKEN_STATE_REVOKED",
    "hash_token",
]
